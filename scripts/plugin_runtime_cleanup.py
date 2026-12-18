#!/usr/bin/env python3
"""Cancel plugin-runtime-review runs left waiting on a pull request's superseded heads.

Run by .github/workflows/plugin-runtime-review-cleanup.yml on every push to a
pull request (pull_request_target, type synchronize). Each push to a gated pull
request starts a plugin-runtime-review run that waits for the owner's approval;
the runs on the heads before it can never be approved usefully, and they sat in
`waiting` until GitHub expired them 30 days later (about 25 at once in
December 2026; adam-agentskills#232, item B5).

What it must never do is cancel a run that still decides the required
`plugin-runtime-approval` context: a cancelled run on a pull request's current
head blocks the merge until someone re-runs it. So a run is cancelled only when
ALL of these hold (select_superseded):

  * it is a plugin-runtime-review.yml run from pull_request_target, still
    `waiting`, on this pull request's head repository and branch;
  * it was created before this cleanup run, so a push that lands while this
    runs can never lose its own run here;
  * its head sha is neither the sha this push delivered nor the pull request's
    live head, read again AFTER the runs were listed, so a force-push back to
    an older sha keeps that sha's run.

It reads the pull request and runs as data through the API and executes
nothing from the pull request. It prints run ids and counts only.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Iterable, List, Mapping, Optional

GATE_WORKFLOW = "plugin-runtime-review.yml"
GATE_PATH = f".github/workflows/{GATE_WORKFLOW}"
API = "https://api.github.com"

log = logging.getLogger("plugin-runtime-cleanup")


class CleanupError(Exception):
    """The cleanup could not read what it needs; nothing was cancelled."""


def _when(stamp: str) -> datetime:
    return datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def select_superseded(runs: Iterable[Mapping], *, head_repo: str, head_ref: str,
                      event_sha: str, live_sha: str, own_run_id: int,
                      own_created_at: str) -> List[int]:
    """The ids of the runs that are safe to cancel, oldest first."""
    keep_shas = {event_sha, live_sha}
    cutoff = _when(own_created_at)
    chosen = []
    for run in runs:
        repo = (run.get("head_repository") or {}).get("full_name")
        if (run.get("id") == own_run_id
                or run.get("event") != "pull_request_target"
                or run.get("path") != GATE_PATH
                or run.get("status") != "waiting"
                or repo != head_repo
                or run.get("head_branch") != head_ref
                or run.get("head_sha") in keep_shas
                or not run.get("created_at")
                or _when(run["created_at"]) >= cutoff):
            continue
        chosen.append(run)
    chosen.sort(key=lambda r: _when(r["created_at"]))
    return [r["id"] for r in chosen]


def _api(method: str, path: str, token: str) -> Optional[dict]:
    req = urllib.request.Request(f"{API}{path}", method=method, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = resp.read()
    return json.loads(body) if body else None


def _waiting_runs(repo: str, head_ref: str, token: str) -> List[dict]:
    runs: List[dict] = []
    page = 1
    while True:
        query = urllib.parse.urlencode({"event": "pull_request_target", "status": "waiting",
                                        "branch": head_ref, "per_page": 100, "page": page})
        data = _api("GET", f"/repos/{repo}/actions/workflows/{GATE_WORKFLOW}/runs?{query}", token)
        batch = (data or {}).get("workflow_runs") or []
        runs.extend(batch)
        if len(batch) < 100:
            return runs
        page += 1


def main(env: Mapping[str, str]) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    try:
        repo, token = env["REPO"], env["GH_TOKEN"]
        pr_number = int(env["PR_NUMBER"])
        own_run_id = int(env["RUN_ID"])
        head_repo, head_ref, event_sha = env["HEAD_REPO"], env["HEAD_REF"], env["EVENT_SHA"]
    except (KeyError, ValueError) as error:
        log.error("::error::missing or malformed input: %s", type(error).__name__)
        return 2
    try:
        own = _api("GET", f"/repos/{repo}/actions/runs/{own_run_id}", token) or {}
        runs = _waiting_runs(repo, head_ref, token)
        # Read the live head AFTER listing: a push between the two keeps its sha.
        live_sha = ((_api("GET", f"/repos/{repo}/pulls/{pr_number}", token) or {})
                    .get("head") or {}).get("sha")
        if not own.get("created_at") or not live_sha:
            raise CleanupError("the API returned no run time or no pull request head")
    except (urllib.error.URLError, CleanupError, json.JSONDecodeError) as error:
        code = getattr(error, "code", "")
        log.error("::error::could not read runs or the pull request (%s %s); cancelled nothing",
                  type(error).__name__, code)
        return 1
    stale = select_superseded(runs, head_repo=head_repo, head_ref=head_ref,
                              event_sha=event_sha, live_sha=live_sha,
                              own_run_id=own_run_id, own_created_at=own["created_at"])
    log.info("%d waiting run(s) on this branch; %d on superseded heads", len(runs), len(stale))
    failed = 0
    for run_id in stale:
        try:
            # force-cancel, not cancel: a run held at the environment's
            # approval gate ignores a plain cancel (the API answers 202 and
            # the run stays `waiting`; seen on adam-agentskills#245, run
            # 49379970955). Safe here because select_superseded only ever
            # picks runs on heads the pull request has left behind.
            _api("POST", f"/repos/{repo}/actions/runs/{run_id}/force-cancel", token)
            log.info("cancelled run %d", run_id)
        except urllib.error.HTTPError as error:
            # 409: the run finished or was cancelled meanwhile. Nothing to do.
            if error.code == 409:
                log.info("run %d was no longer cancellable (409)", run_id)
            else:
                failed += 1
                log.warning("::warning::could not cancel run %d (HTTP %s)", run_id, error.code)
        except urllib.error.URLError as error:
            failed += 1
            log.warning("::warning::could not cancel run %d (%s)", run_id, type(error).__name__)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(os.environ))
