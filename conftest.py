"""Shared pytest setup for the whole suite (scripts/ and every skill's tests).

PowerShell probe. A test that shells out to `pwsh` needs one that can START,
not just one on PATH. A snap-packaged `pwsh` on a workstation cannot start
inside the PID namespace the fleet guidance asks spawning suites to run in
(`unshare --user --map-current-user --pid --fork --mount-proc`): it exits 46
with `cannot create transient scope`. Dozens of tests then fail for a reason
that is the machine's, not the code's.

The rule, in one place:
- no `pwsh` at all: skip, naming that;
- a `pwsh` that cannot start (non-zero exit, timeout or OSError from
  `pwsh -NoProfile -NonInteractive -Command exit 0`): skip locally with the
  cause, but FAIL when CI is set (`CI=true` or `GITHUB_ACTIONS=true`), because
  the CI runners ship a working `pwsh` and a broken one there is a real
  problem a skip would hide.

Use it as `@pytest.mark.needs_pwsh` (PATH `pwsh`) or
`@pytest.mark.needs_pwsh(PWSH)` (a named executable) on a test, or call the
`require_pwsh` fixture's function from another fixture.

Shards. CI splits the Windows suite over several machines
(`pytest-windows-shard` in .github/workflows/ci.yml). Each one sets
PYTEST_SHARD_INDEX and PYTEST_SHARD_TOTAL, and this file keeps the tests whose
node id hashes to that index. With neither variable set, every test runs. A
value that cannot be used (one variable without the other, a non-integer, an
index outside 0..total-1) ends the run with a usage error rather than
selecting nothing: a shard that ran no tests and passed would turn a required
check green on tests nobody ran.
"""
import functools
import os
import shutil
import subprocess
import zlib

import pytest

PROBE_TIMEOUT_SECONDS = 30


def _in_ci(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get("CI") == "true" or environ.get("GITHUB_ACTIONS") == "true"


@functools.lru_cache(maxsize=None)
def pwsh_unstartable_reason(path):
    """None when `path` starts and exits 0; else a short cause."""
    try:
        proc = subprocess.run(
            [path, "-NoProfile", "-NonInteractive", "-Command", "exit 0"],
            capture_output=True, text=True, timeout=PROBE_TIMEOUT_SECONDS,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        return f"it did not exit within {PROBE_TIMEOUT_SECONDS}s"
    except OSError as exc:
        return f"it could not be executed ({type(exc).__name__})"
    if proc.returncode == 0:
        return None
    detail = ((proc.stderr or "").strip() or (proc.stdout or "").strip()).splitlines()
    detail = detail[0][:200] if detail else "no output"
    hint = ""
    if "/snap/" in path or "transient scope" in detail:
        hint = " (a snap-packaged pwsh cannot start inside a PID namespace)"
    return f"it exited {proc.returncode}: {detail}{hint}"


def require_pwsh_or_skip(path=None):
    """Skip or fail the running test unless `path` (default: PATH pwsh) starts."""
    path = path or shutil.which("pwsh")
    if not path:
        pytest.skip("pwsh (PowerShell 7+) is not on PATH")
    reason = pwsh_unstartable_reason(path)
    if reason is None:
        return
    message = f"pwsh at {path} cannot start: {reason}"
    if _in_ci():
        pytest.fail(message + "; CI runners ship a working pwsh, so this is not skipped")
    pytest.skip(message)


SHARD_INDEX_ENV = "PYTEST_SHARD_INDEX"
SHARD_TOTAL_ENV = "PYTEST_SHARD_TOTAL"


def shard_selection(environ=None):
    """(index, total) from the environment, or None when sharding is off."""
    environ = os.environ if environ is None else environ
    raw = {name: environ.get(name) for name in (SHARD_INDEX_ENV, SHARD_TOTAL_ENV)}
    if all(value is None for value in raw.values()):
        return None
    values = {}
    for name, value in raw.items():
        try:
            values[name] = int(str(value).strip(), 10)
        except ValueError:
            raise pytest.UsageError(
                f"{name} must be an integer when either shard variable is set; "
                f"got {value!r}"
            ) from None
    index, total = values[SHARD_INDEX_ENV], values[SHARD_TOTAL_ENV]
    if total < 1 or not 0 <= index < total:
        raise pytest.UsageError(
            f"{SHARD_INDEX_ENV}={index} is outside 0..{total - 1} "
            f"({SHARD_TOTAL_ENV}={total})"
        )
    return index, total


def in_shard(nodeid, index, total):
    """Whether the test `nodeid` belongs to shard `index` of `total`.

    crc32 of the node id, not `hash()`: it is the same in every process, so
    the xdist workers and the controller agree on the selection.
    """
    return zlib.crc32(nodeid.encode("utf-8")) % total == index


def pytest_collection_modifyitems(config, items):
    selection = shard_selection()
    if selection is None:
        return
    index, total = selection
    kept = [item for item in items if in_shard(item.nodeid, index, total)]
    dropped = [item for item in items if not in_shard(item.nodeid, index, total)]
    if dropped:
        config.hook.pytest_deselected(items=dropped)
        items[:] = kept


def pytest_configure(config):
    # Read here as well, so a bad shard value stops the run before any worker
    # starts instead of surfacing as a collection error in each of them.
    shard_selection()
    config.addinivalue_line(
        "markers",
        "needs_pwsh(path=None): needs a pwsh that starts; skipped locally when it "
        "is absent or cannot start, failed when it cannot start under CI",
    )


def pytest_runtest_setup(item):
    marker = item.get_closest_marker("needs_pwsh")
    if marker is not None:
        # An explicit None means "the caller found no pwsh": skip, never fall
        # back to a different one.
        if marker.args:
            if not marker.args[0]:
                pytest.skip("pwsh (PowerShell 7+) is not on PATH")
            require_pwsh_or_skip(marker.args[0])
        else:
            require_pwsh_or_skip()


@pytest.fixture(scope="session")
def require_pwsh():
    """The skip-or-fail function, for fixtures that run pwsh."""
    return require_pwsh_or_skip
