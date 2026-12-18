#!/usr/bin/env bash
# .agent-checks/local.sh — this repo's own agent-checks (see the runner,
# .githooks/agent-checks, "Repo-local checks").
#
# At pre-push, run the `consistency` job's lock and version checks, so a stale
# skills.lock or a bundle whose version did not move is refused before the
# push instead of after a 12-minute CI run. In the two weeks to 2026-12-14,
# 6 of ci.yml's 14 failed runs were these two checks (issue 232, item B3).
#
# Every other event exits 0 with no output: the runner calls this file on
# every event, `ci` included, and the required `agent-checks` job has no
# PyYAML and must print exactly what it printed before this file existed.
#
# At pre-push it SKIPS, with a notice, whenever its answer could be about
# something other than what is being pushed:
#   * the pushed commit (AGENT_CHECKS_REV) is not HEAD — the checks read the
#     working tree, which is HEAD's;
#   * the working tree differs from HEAD (tracked changes anywhere, or
#     untracked files under plugins/, which both checks read);
#   * python3 or PyYAML is missing;
#   * the lock's pinned commit is not in this clone ("cannot resolve ref": a
#     shallow clone may lack it), or no default-branch base can be found for
#     the version check.
# CI still runs every one of these checks, so a skip loses nothing but time.
set -uo pipefail

event=${1:-}
[ "$event" = pre-push ] || exit 0

note() { printf 'agent-checks (local): %s\n' "$*" >&2; }
skip() { note "skipped the lock and version checks: $*. CI still runs them."; exit 0; }

head=$(git rev-parse --verify -q HEAD) || skip "no HEAD commit"
[ "${AGENT_CHECKS_REV:-}" = "$head" ] || skip "the pushed commit is not HEAD"
[ -z "$(git status --porcelain --untracked-files=no)" ] \
  || skip "the working tree has uncommitted changes"
[ -z "$(git status --porcelain --untracked-files=all -- plugins)" ] \
  || skip "plugins/ has untracked files"
py=${AGENT_CHECKS_PYTHON:-python3}
command -v "$py" >/dev/null 2>&1 || skip "$py is not on PATH"
"$py" -c 'import yaml' >/dev/null 2>&1 || skip "PyYAML is not installed (pip install -r requirements-dev.txt)"

status=0
# run <label> <args...> — one check; refuse on failure, skip on a missing ref.
run() {
  local label=$1 out rc=0
  shift
  out=$("$py" "$@" 2>&1) || rc=$?
  [ "$rc" -eq 0 ] && return 0
  case "$out" in
    *"cannot resolve ref"*)
      note "skipped '$label': this clone lacks a commit it needs (a shallow clone?). CI still runs it."
      return 0 ;;
  esac
  printf '%s\n' "$out" >&2
  note "'$label' failed (exit $rc). The consistency job in ci.yml would fail the same way."
  status=1
}

run "skills.lock is faithful to its pinned ref" scripts/generate_skills_lock.py --check
run "skills.lock describes the current bundle" scripts/generate_skills_lock.py --check-current

default=$(git symbolic-ref -q --short refs/remotes/origin/HEAD 2>/dev/null) || default=origin/main
if base=$(git merge-base HEAD "$default" 2>/dev/null); then
  run "bundle versions moved with bundle content" scripts/check_plugin_versions.py --base "$base"
else
  note "skipped 'bundle versions moved with bundle content': no merge base with $default. CI still runs it."
fi

if [ "$status" -ne 0 ]; then
  note "fix: for the lock, commit the bundle change, run 'python3 scripts/generate_skills_lock.py --repin' and commit skills.lock on its own; for the version, raise the bundle's version in both of its plugin.json files. Then push again."
fi
exit "$status"
