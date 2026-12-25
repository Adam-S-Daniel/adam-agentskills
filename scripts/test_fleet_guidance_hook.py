#!/usr/bin/env python3
"""Tests for adam-anything-anywhere's fleet-guidance SessionStart hook (ADR 0023).

Covers plugins/adam-anything-anywhere/hooks/: on-session-start.sh (the plugin's
own hook, run in place), the bundled fleet-memory.sh and fleet-guidance.md it
installs through, and the shape of hooks/claude-code.json and the manifests.

Hermetic and deterministic:
  - the raw download never touches the network: PATH starts with a tmp dir
    holding a FAKE curl (a small bash script the fixture writes). It records its
    argv, then serves a canned base.md and exits with a canned status; any
    other URL exits 6;
  - the commit lookup runs REAL git against a local bare repository standing in
    for GitHub: a tmp global git config (GIT_CONFIG_GLOBAL, with
    GIT_CONFIG_NOSYSTEM=1) maps https://github.com/Adam-S-Daniel/_agent-guidance
    onto it with url.<file-url>.insteadOf. Its refs/heads/main is one commit made
    with fixed author and committer dates (@1700000000 +0000);
  - HOME, CLAUDE_CONFIG_DIR, XDG_STATE_HOME, XDG_CACHE_HOME, TMPDIR and
    CLAUDE_PROJECT_DIR (an empty dir) are tmp dirs, CODEX_HOME names a path that
    does not exist, and every FLEET_* variable is unset unless a case sets it.
    The session's environment is built from scratch, so nothing leaks in. Every
    hook run starts in CLAUDE_PROJECT_DIR, as Claude Code starts a hook, so a
    file the hook read from $PWD would be the planted one;
  - GIT_ALLOW_PROTOCOL=file lets the hook's git reach the local bare repo even
    though the hook allows only https. A case that needs another protocol sets
    it, or unsets it to test the hook's own protocol settings;
  - a recording `sleep` first on PATH logs the pid of every sleep the hook
    starts, and every run checks that none is left alive;
  - the commit and the base.md bytes are invented. No fixed sleeps and no wall
    clock. The timeouts are deadline guards on a subprocess, and the stalled-fetch
    cases poll a log file or a pid only up to a monotonic deadline. The case that
    kills the hook outright gates the watchdog's own sleep on a fifo, so no limit
    has to elapse; the one timing case measures a good run against a limit three
    times longer than it may take.

The shell-driven tests are POSIX-only; the shape tests also run on Windows.

Run: python3 -m pytest scripts/test_fleet_guidance_hook.py -q
"""

import hashlib
import http.server
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_consistency  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
PLUGIN = REPO / "plugins" / "adam-anything-anywhere"
HOOKS = PLUGIN / "hooks"
GUIDANCE = HOOKS / "fleet-guidance"
ON_SESSION_START = GUIDANCE / "on-session-start.sh"
FLEET_MEMORY = GUIDANCE / "fleet-memory.sh"
BUNDLED_PAYLOAD = GUIDANCE / "fleet-guidance.md"
BASH = shutil.which("bash")

posix_only = pytest.mark.skipif(
    os.name == "nt" or BASH is None or shutil.which("ps") is None,
    reason="drives the hook scripts with a POSIX bash, a fake curl, real git and ps")

# The bytes every base.md starts with, and so every payload the hook accepts.
HEADER = ("# AGENTS.md\n\n> **Managed by [`_agent-guidance`].**").encode()
BODY_TAIL = (b"\n> Edit only below the `## Repo-specific additions` header.\n"
             b"> Everything above it will be overwritten on the next sync.\n\n")

SCHEDULE_PATH = "experiments/trimmed-guidance/schedule.json"
TRIMMED_PATH = "experiments/trimmed-guidance/base-trimmed.md"
MAX_BYTES = 1048576
EPOCH = 1700000000  # the committer time of the invented main commit
REMOTE_URL = "https://github.com/Adam-S-Daniel/_agent-guidance"
SOURCE_LINE = ("fleet-guidance-source: the adam-anything-anywhere plugin's bundled copy "
               "({reason}), which can be older than _agent-guidance main")

FAKE_CURL = r"""#!/usr/bin/env bash
printf '%s\t' "$@" >> "$FAKE_CURL_LOG"
printf '\n' >> "$FAKE_CURL_LOG"
url=""
out=""
while [ $# -gt 0 ]; do
  case "$1" in
    -o) out="$2"; shift ;;
    https://*) url="$1" ;;
  esac
  shift
done
case "$url" in
  # The experiment files: absent (HTTP 404, curl exit 22) unless a case serves them.
  */experiments/trimmed-guidance/schedule.json)
    [ -n "${FAKE_SCHEDULE_BODY:-}" ] || exit 22
    body="$FAKE_SCHEDULE_BODY"; code="${FAKE_SCHEDULE_EXIT:-0}" ;;
  */experiments/trimmed-guidance/base-trimmed.md)
    [ -n "${FAKE_TRIMMED_BODY:-}" ] || exit 22
    body="$FAKE_TRIMMED_BODY"; code="${FAKE_TRIMMED_EXIT:-0}" ;;
  https://raw.githubusercontent.com/*) body="$FAKE_RAW_BODY"; code="${FAKE_RAW_EXIT:-0}" ;;
  *) exit 6 ;;
esac
if [ -n "$out" ]; then cp -- "$body" "$out"; fi
exit "$code"
"""

# A git that records its argv and runs the real one. With CRLF, the one call that
# prints the commit line (`log ... FETCH_HEAD`) ends it with \r\n, the way a
# Windows git can.
GIT_WRAPPER = r"""#!/usr/bin/env bash
printf '%s\t' "$@" >> LOG_FILE
printf '\n' >> LOG_FILE
if [ "CRLF_FLAG" = 1 ]; then
  case " $* " in
    *" log "*" FETCH_HEAD "*)
      REAL_GIT "$@" | awk '{ printf "%s\r\n", $0 }'
      exit "${PIPESTATUS[0]}"
      ;;
  esac
fi
exec REAL_GIT "$@"
"""

# A sleep that records its pid and arguments and becomes the real one (exec keeps
# the pid). The hook starts one for its fetch watchdog; every run checks that none
# is left.
FAKE_SLEEP = r"""#!/usr/bin/env bash
printf '%s %s\n' "$$" "$*" >> "$FAKE_SLEEP_LOG"
exec REAL_SLEEP "$@"
"""

# A sleep for the watchdog that does not count down: `sleep GATED_ARG` logs like
# any other, then ends with status 0, as if the full time had passed, the moment
# one byte arrives on the fifo GATE_FIFO. It keeps the name `sleep`, so the
# leftover check still sees it. Any other `sleep` is the real one.
GATED_SLEEP = r"""#!/usr/bin/env bash
printf '%s %s\n' "$$" "$*" >> "$FAKE_SLEEP_LOG"
if [ "$1" = GATED_ARG ]; then
  exec -a sleep head -c 1 GATE_FIFO
fi
exec REAL_SLEEP "$@"
"""

# A pgrep that records its argv and runs the real one. The hook's stop_pid calls
# it before it signals anything, so a log line means a stop was attempted.
FAKE_PGREP = r"""#!/usr/bin/env bash
printf '%s\n' "$*" >> "$FAKE_PGREP_LOG"
exec REAL_PGREP "$@"
"""

# A pgrep whose FIRST call logs and then holds until one byte arrives on the fifo
# HOLD_FIFO, so a test can keep the hook inside its cleanup (stop_pid calls pgrep)
# while it sends a second signal. Later calls, and the held one once released, run
# the real pgrep.
HELD_PGREP = r"""#!/usr/bin/env bash
if [ ! -e HOLD_MARK ]; then
  : > HOLD_MARK
  printf '%s\n' "$*" >> "$FAKE_PGREP_LOG"
  head -c 1 HOLD_FIFO > /dev/null
fi
exec REAL_PGREP "$@"
"""

# A git that stalls: the real one for every subcommand but `fetch`, where it logs
# its pid and hangs for 30 s, the way a fetch to a blackholed proxy does.
# HANG_COMMAND is `exec sleep 30` (git itself hangs), or `sleep 30 & wait` (git
# hands the transfer to a child, as it does to git remote-https, and hangs
# waiting for it), or the same with a TERM trap that records the signal in
# $FAKE_TERM_LOG, so a test can see that something stopped it.
STALLED_GIT = r"""#!/usr/bin/env bash
for arg in "$@"; do
  if [ "$arg" = fetch ]; then
    printf '%s\n' "$$" >> STALL_LOG
    HANG_COMMAND
  fi
done
exec REAL_GIT "$@"
"""
STALLS = {
    "git-hangs": "exec sleep 30",
    "child-hangs": "sleep 30 & wait",
    "term-recorded": "trap 'echo TERM >> \"$FAKE_TERM_LOG\"; exit 143' TERM; sleep 30 & wait",
}

# A git whose fetch waits until the hook's watchdog has started its sleep (the
# sleep log has a line), so a test can read the watchdog's limit without racing a
# fetch that ends first. Busy-waits, bounded by SECONDS.
HELD_GIT = r"""#!/usr/bin/env bash
for arg in "$@"; do
  if [ "$arg" = fetch ]; then
    SECONDS=0
    while [ ! -s "$FAKE_SLEEP_LOG" ] && [ "$SECONDS" -lt 10 ]; do :; done
    break
  fi
done
exec REAL_GIT "$@"
"""

# An ssh that records that it ran and fails.
FAKE_SSH = r"""#!/usr/bin/env bash
printf '%s\t' "$@" >> "$FAKE_SSH_LOG"
printf '\n' >> "$FAKE_SSH_LOG"
exit 1
"""

# An askpass program that records that it was asked and answers.
ASKPASS_LOGGER = r"""#!/usr/bin/env bash
printf '%s\n' "$*" >> ASKPASS_LOG
printf 'nobody\n'
"""

# A gpg that prints a report on stderr, the way gpg does for a signed commit.
FAKE_GPG = r"""#!/usr/bin/env bash
echo "gpg: Signature made, using an invented key" >&2
echo 'gpg: Good signature from "Example Person"' >&2
echo "[GNUPG:] GOODSIG 0000000000000000 Example Person"
exit 0
"""


def clean_path():
    return os.pathsep.join(p for p in os.environ.get("PATH", "").split(os.pathsep)
                           if p and "/mnt/" not in p)


def sha8(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:8]


END_MARK = "<!-- END FLEET GUIDANCE -->"
CHECK_PREFIX = "fleet-guidance check value: "


def check_value(data: bytes) -> str:
    """The value fleet-memory.sh writes into the block: the LAST 8 hex of the
    payload's sha256. The verdict's version id is the FIRST 8."""
    return hashlib.sha256(data).hexdigest()[56:]


def assert_check_line_before_end_marker(text: str, data: bytes):
    """The installed block ends with the check line for `data`, on the line just
    above the END marker, and the marker appears once."""
    lines = text.split("\n")
    assert lines.count(END_MARK) == 1, lines.count(END_MARK)
    end = lines.index(END_MARK)
    assert lines[end - 1] == CHECK_PREFIX + check_value(data), lines[max(end - 3, 0):end + 1]


def payload(canary: str, size: int = 0) -> bytes:
    """A body that passes the hook's validation, padded to `size` bytes if given."""
    body = HEADER + BODY_TAIL + canary.encode() + b"\n"
    if size:
        assert len(body) <= size
        body += b"x" * (size - len(body))
    return body


def tool_farm(directory: Path, leave_out) -> Path:
    """A directory of symlinks to every tool on the clean PATH except `leave_out`.

    Only executable files count, as in a PATH lookup: a non-executable file that
    shares a tool's name earlier on PATH (a sourced `env` script in a shell
    tool's bin directory) must not shadow the real tool."""
    directory.mkdir(parents=True, exist_ok=True)
    for entry in clean_path().split(os.pathsep):
        folder = Path(entry)
        if not folder.is_dir():
            continue
        for tool in folder.iterdir():
            if leave_out(tool.name) or (directory / tool.name).exists() \
                    or (directory / tool.name).is_symlink() \
                    or not (tool.is_file() and os.access(tool, os.X_OK)):
                continue
            (directory / tool.name).symlink_to(tool)
    return directory


@posix_only
def test_tool_farm_skips_a_non_executable_file_that_shadows_a_tool(tmp_path, monkeypatch):
    shadow = tmp_path / "shadow"
    shadow.mkdir()
    (shadow / "env").write_text("# sourced, not run\n", encoding="utf-8")
    (shadow / "env").chmod(0o644)
    monkeypatch.setenv("PATH", os.pathsep.join([str(shadow), "/usr/bin", "/bin"]))
    farm = tool_farm(tmp_path / "farm", lambda name: False)
    assert os.access(farm / "env", os.X_OK)
    assert (farm / "env").resolve() != (shadow / "env").resolve()


def process_args(pid: int):
    """The command line of a live process, or None when it is gone or a zombie."""
    proc = subprocess.run(["ps", "-o", "stat=,args=", "-p", str(pid)],
                          capture_output=True, text=True)
    line = proc.stdout.strip()
    if proc.returncode != 0 or not line:
        return None
    state, _, args = line.partition(" ")
    return None if state.startswith("Z") else args.strip()


def live_sleeps(pids):
    """(pid, args) of every pid in `pids` that is a live `sleep`. A pid of 1 or
    less is never looked at, let alone signalled."""
    found = []
    for pid in pids:
        if not isinstance(pid, int) or pid <= 1:
            continue
        args = process_args(pid)
        if args and os.path.basename(args.split()[0]) == "sleep":
            found.append((pid, args))
    return found


def parent_pid(pid: int) -> int:
    proc = subprocess.run(["ps", "-o", "ppid=", "-p", str(pid)], capture_output=True, text=True)
    assert proc.returncode == 0 and proc.stdout.strip().isdigit(), (pid, proc)
    return int(proc.stdout.strip())


def kill_if_ours(pid, marker: str):
    """SIGKILL `pid` if it is a live process whose command line holds `marker`.
    A pid of 1 or less is never looked at, let alone signalled."""
    if not isinstance(pid, int) or pid <= 1:
        return
    args = process_args(pid)
    if args and marker in args:
        os.kill(pid, signal.SIGKILL)


def wait_until(condition, what: str, timeout: float = 60):
    """Poll `condition` until it holds. The monotonic deadline is only the guard
    against a case that hangs; nothing here waits a fixed time."""
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, f"timed out waiting for {what}"
        time.sleep(0.01)


def snapshot(directory: Path) -> dict:
    """Every path under `directory` with its bytes, to prove nothing was written."""
    return {str(p.relative_to(directory)): (p.read_bytes() if p.is_file() else None)
            for p in sorted(directory.rglob("*"))}


class World:
    """One tmp HOME, one fake curl, a local bare repo as GitHub, and the canned
    answers they serve."""

    def __init__(self, tmp_path: Path):
        self.tmp = tmp_path
        self.home = tmp_path / "home"
        self.claude_dir = tmp_path / "claude"
        self.tmpdir = tmp_path / "tmpdir"
        self.bin = tmp_path / "bin"
        self.project = tmp_path / "project"  # CLAUDE_PROJECT_DIR: empty
        # Claude Code starts a hook with the project directory as its cwd.
        self.cwd = self.project
        for d in (self.home, self.tmpdir, self.bin, self.project):
            d.mkdir()
        self.log = tmp_path / "curl.log"
        self.log.write_text("", encoding="utf-8")
        curl = self.bin / "curl"
        curl.write_text(FAKE_CURL, encoding="utf-8")
        curl.chmod(0o755)
        self.sleep_log = tmp_path / "sleep.log"
        self.pgrep_log = tmp_path / "pgrep.log"
        self.term_log = tmp_path / "term.log"
        real_sleep = shutil.which("sleep", path=clean_path())
        assert real_sleep is not None
        self.install(self.bin / "sleep",
                     FAKE_SLEEP.replace("REAL_SLEEP", shlex.quote(real_sleep)))
        self.schedule_body = None
        self.trimmed_body = None
        self.raw_body = tmp_path / "raw.md"
        self.fetched = payload("FETCHED CANARY")
        self.set_raw(self.fetched)
        self.path = f"{self.bin}{os.pathsep}{clean_path()}"
        self.git_log = tmp_path / "git.log"
        # The bare repo that stands in for GitHub, and the config that maps to it.
        self.remote = tmp_path / "remote.git"
        self.gitconfig = tmp_path / "gitconfig"
        self.git("init", "-q", "--bare", "-b", "main", str(self.remote))
        self.git("--git-dir", str(self.remote), "config", "uploadpack.allowFilter", "true")
        self.sha = self.commit(EPOCH)
        self.map_remote(self.remote)

    # --- the fake GitHub ---------------------------------------------------------

    def git(self, *args, when=None, text_input=None) -> str:
        env = {
            "PATH": clean_path(), "HOME": str(self.home), "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_AUTHOR_NAME": "Example Person",
            "GIT_AUTHOR_EMAIL": "person@example.com", "GIT_COMMITTER_NAME": "Example Person",
            "GIT_COMMITTER_EMAIL": "person@example.com",
        }
        if when is not None:
            env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = when
        proc = subprocess.run(["git", *args], env=env, input=text_input,
                              capture_output=True, text=True)
        assert proc.returncode == 0, (args, proc.stderr)
        return proc.stdout.strip()

    def remote_git(self, *args, **kwargs) -> str:
        return self.git("--git-dir", str(self.remote), *args, **kwargs)

    def commit(self, epoch: int, branch: str = "main", parent: str = None) -> str:
        """Make one commit with committer time `epoch` the tip of `branch`."""
        when = f"@{epoch} +0000"
        tree = self.remote_git("mktree", text_input="")
        parents = ["-p", parent] if parent else []
        sha = self.remote_git("commit-tree", tree, *parents, "-m", "carry the guidance",
                              when=when)
        self.remote_git("update-ref", f"refs/heads/{branch}", sha)
        assert re.fullmatch(r"[0-9a-f]{40}", sha), sha
        return sha

    def map_remote(self, target: Path):
        """Point https://github.com/Adam-S-Daniel/_agent-guidance at `target`."""
        self.map_url(target.as_uri())

    def map_url(self, base: str):
        """Point the remote at `base`, with url.<base>.insteadOf, replacing any
        config set so far."""
        self.gitconfig.unlink(missing_ok=True)
        self.add_config(f"url.{base}.insteadOf", REMOTE_URL)

    def add_config(self, key: str, value: str):
        """Add one setting to the user's global git config."""
        self.git("config", "--file", str(self.gitconfig), key, value)

    def signed_commit(self, epoch: int) -> str:
        """Like commit(), but the commit object carries a gpgsig header."""
        tree = self.remote_git("mktree", text_input="")
        when = f"{epoch} +0000"
        who = f"Example Person <person@example.com> {when}"
        raw = (f"tree {tree}\nauthor {who}\ncommitter {who}\n"
               "gpgsig -----BEGIN PGP SIGNATURE-----\n \n AAAAexample\n"
               " -----END PGP SIGNATURE-----\n\ncarry the guidance\n")
        sha = self.remote_git("hash-object", "-t", "commit", "-w", "--stdin", text_input=raw)
        self.remote_git("update-ref", "refs/heads/main", sha)
        return sha

    def install(self, path: Path, text: str):
        path.write_text(text, encoding="utf-8")
        path.chmod(0o755)

    @property
    def raw_url(self) -> str:
        return (f"https://raw.githubusercontent.com/Adam-S-Daniel/_agent-guidance/"
                f"{self.sha}/agents-md/base.md")

    def wrap_git(self, crlf: bool = False):
        """Put a recording git first on PATH; it runs the real one."""
        real = shutil.which("git", path=clean_path())
        assert real is not None
        script = (GIT_WRAPPER.replace("LOG_FILE", shlex.quote(str(self.git_log)))
                  .replace("CRLF_FLAG", "1" if crlf else "0")
                  .replace("REAL_GIT", shlex.quote(real)))
        self.install(self.bin / "git", script)

    def hold_git(self):
        """Put a git first on PATH whose fetch waits for the watchdog to start."""
        real = shutil.which("git", path=clean_path())
        assert real is not None
        self.install(self.bin / "git", HELD_GIT.replace("REAL_GIT", shlex.quote(real)))

    def stall_git(self, how: str = "git-hangs"):
        """Put a git first on PATH whose fetch hangs for 30 s, in the way STALLS
        names. Returns the file that gets the pid of each stalled fetch."""
        real = shutil.which("git", path=clean_path())
        assert real is not None
        stalls = self.tmp / "stall.log"
        self.install(self.bin / "git", STALLED_GIT.replace("STALL_LOG", shlex.quote(str(stalls)))
                     .replace("HANG_COMMAND", STALLS[how]).replace("REAL_GIT", shlex.quote(real)))
        return stalls

    def gate_sleep(self, limit: int) -> Path:
        """Put a sleep first on PATH whose `sleep <limit>` (the watchdog's) does not
        count down: it ends, status 0, when one byte is written to the returned
        fifo. The caller opens the fifo O_RDWR first, so the sleep's own open of it
        never blocks."""
        gate = self.tmp / "sleep.gate"
        os.mkfifo(gate)
        real_sleep = shutil.which("sleep", path=clean_path())
        assert real_sleep is not None
        self.install(self.bin / "sleep",
                     GATED_SLEEP.replace("GATED_ARG", str(limit))
                     .replace("GATE_FIFO", shlex.quote(str(gate)))
                     .replace("REAL_SLEEP", shlex.quote(real_sleep)))
        return gate

    def record_pgrep(self) -> Path:
        """Put a recording pgrep first on PATH. Returns the file it logs to."""
        real = shutil.which("pgrep", path=clean_path())
        assert real is not None
        self.install(self.bin / "pgrep", FAKE_PGREP.replace("REAL_PGREP", shlex.quote(real)))
        return self.pgrep_log

    def hold_pgrep(self) -> Path:
        """Put a pgrep first on PATH whose first call logs to pgrep_log and then
        holds until one byte is written to the returned fifo (the caller opens it
        O_RDWR first)."""
        real = shutil.which("pgrep", path=clean_path())
        assert real is not None
        hold = self.tmp / "pgrep.hold"
        os.mkfifo(hold)
        self.install(self.bin / "pgrep",
                     HELD_PGREP.replace("HOLD_MARK", shlex.quote(str(self.tmp / "pgrep.held")))
                     .replace("HOLD_FIFO", shlex.quote(str(hold)))
                     .replace("REAL_PGREP", shlex.quote(real)))
        return hold

    def git_calls(self):
        text = self.git_log.read_text(encoding="utf-8") if self.git_log.exists() else ""
        return [line.rstrip("\t").split("\t") for line in text.splitlines()]

    # --- the session --------------------------------------------------------------

    @property
    def claude_md(self) -> Path:
        return self.claude_dir / "CLAUDE.md"

    def set_raw(self, data: bytes):
        self.raw_body.write_bytes(data)

    def env(self, **extra) -> dict:
        env = {
            "PATH": self.path, "HOME": str(self.home),
            "CLAUDE_CONFIG_DIR": str(self.claude_dir),
            "CODEX_HOME": str(self.tmp / "no-codex"),
            "TMPDIR": str(self.tmpdir),
            "XDG_STATE_HOME": str(self.tmp / "state"),
            "XDG_CACHE_HOME": str(self.tmp / "cache"),
            "PYTHONIOENCODING": "utf-8",
            "CLAUDE_PROJECT_DIR": str(self.project),
            "GIT_CONFIG_GLOBAL": str(self.gitconfig), "GIT_CONFIG_NOSYSTEM": "1",
            "FAKE_CURL_LOG": str(self.log),
            "FAKE_RAW_BODY": str(self.raw_body),
            **({"FAKE_SCHEDULE_BODY": str(self.schedule_body)} if self.schedule_body else {}),
            **({"FAKE_TRIMMED_BODY": str(self.trimmed_body)} if self.trimmed_body else {}),
            "FAKE_SLEEP_LOG": str(self.sleep_log),
            "FAKE_PGREP_LOG": str(self.pgrep_log),
            "FAKE_TERM_LOG": str(self.term_log),
            # The hook allows only https. The local bare repo that stands in for
            # GitHub is a file URL, so the fixture lets that through.
            "GIT_ALLOW_PROTOCOL": "file",
        }
        for key, value in extra.items():
            if value is None:
                env.pop(key, None)
            else:
                env[key] = value
        return env

    def sleeps(self):
        """(pid, [argv]) of every sleep the hook started."""
        text = self.sleep_log.read_text(encoding="utf-8") if self.sleep_log.exists() else ""
        return [(int(line.split()[0]), line.split()[1:]) for line in text.splitlines()
                if line.split() and line.split()[0].isdigit()]

    def sleeper_pids(self):
        return [pid for pid, _argv in self.sleeps()]

    def reap_sleeps(self):
        """Kill every sleep the hook started that is still alive, and return them."""
        survivors = live_sleeps(self.sleeper_pids())
        for pid, _args in survivors:
            os.kill(pid, signal.SIGKILL)
        return survivors

    def run(self, *args, timeout=120, **extra):
        try:
            proc = subprocess.run([BASH, str(ON_SESSION_START), *args], env=self.env(**extra),
                                  cwd=str(self.cwd), stdin=subprocess.DEVNULL,
                                  capture_output=True, encoding="utf-8", timeout=timeout)
        finally:
            survivors = self.reap_sleeps()
        # A hook that drives a spawn must not leave it behind.
        assert survivors == [], survivors
        assert proc.returncode == 0, proc
        # curl reads ~/.curlrc unless -q is its FIRST argument: a curlrc could
        # print into the session or turn redirects back on.
        for argv in self.curl_calls():
            assert argv[0] == "-q", argv
        return proc

    def curl_calls(self):
        text = self.log.read_text(encoding="utf-8") if self.log.exists() else ""
        return [line.rstrip("\t").split("\t") for line in text.splitlines()]

    def urls(self):
        found = []
        for argv in self.curl_calls():
            urls = [a for a in argv if a.startswith("https://")]
            assert len(urls) == 1, argv
            found.append(urls[0])
        return found

    def serve_schedule(self, text, **kwargs):
        """Serve `text` (a dict is dumped as JSON) as the experiment schedule."""
        if not isinstance(text, str):
            text = json.dumps(schedule(**kwargs), indent=2) if text is None else json.dumps(text)
        self.schedule_body = self.tmp / "schedule.json"
        self.schedule_body.write_text(text, encoding="utf-8")

    def serve_trimmed(self, data: bytes):
        self.trimmed_body = self.tmp / "trimmed.md"
        self.trimmed_body.write_bytes(data)

    @property
    def arm_log(self) -> Path:
        return self.tmp / "state" / "fleet-guidance" / "arm-log.tsv"

    def arm_lines(self):
        text = self.arm_log.read_text(encoding="utf-8") if self.arm_log.exists() else ""
        return [line.split("\t") for line in text.splitlines()]

    def base_urls(self):
        """Every URL fetched except the experiment switch's two files."""
        return [u for u in self.urls() if "/experiments/" not in u]

    @property
    def schedule_url(self) -> str:
        return (f"https://raw.githubusercontent.com/Adam-S-Daniel/_agent-guidance/"
                f"{self.sha}/{SCHEDULE_PATH}")

    @property
    def trimmed_url(self) -> str:
        return (f"https://raw.githubusercontent.com/Adam-S-Daniel/_agent-guidance/"
                f"{self.sha}/{TRIMMED_PATH}")

    def preinstall(self, canary: str, stamp: int):
        """Install a block by running the bundled fleet-memory.sh directly."""
        source = self.tmp / f"preinstall-{canary.replace(' ', '-')}.md"
        source.write_bytes(payload(canary))
        proc = subprocess.run(
            [BASH, str(FLEET_MEMORY)],
            env=self.env(FLEET_GUIDANCE_PAYLOAD=str(source),
                         FLEET_GUIDANCE_PAYLOAD_STAMP=str(stamp)),
            cwd=str(self.cwd), stdin=subprocess.DEVNULL, capture_output=True,
            encoding="utf-8", timeout=120)
        assert proc.returncode == 0 and proc.stdout.startswith("fleet-guidance: installed"), proc


def schedule(**override) -> dict:
    """An invented schedule: four days from 2031-03-01, trimmed on days 0 and 2."""
    base = {
        "start": "2031-03-01", "end": "2031-03-04", "timezone": "America/New_York",
        "seed": 12345, "laptop_arms": ["trimmed", "full", "trimmed", "full"],
        "cloud_trimmed_share": 0.5, "trimmed_payload": TRIMMED_PATH,
    }
    base.update(override)
    return base


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def verdict_version(stdout: str) -> str:
    match = re.match(r"fleet-guidance: (?:installed|current) \(v([0-9a-f]{8}), \d+ bytes\)",
                     stdout.splitlines()[0])
    assert match, stdout
    return match.group(1)


def assert_temp_dir_gone(world: World):
    assert list(world.tmpdir.glob("fleet-guidance.*")) == []


def assert_bundled_fallback(world: World, proc, reason: str):
    lines = proc.stdout.splitlines()
    assert len(lines) == 2, proc.stdout
    assert verdict_version(proc.stdout) == sha8(BUNDLED_PAYLOAD.read_bytes())
    assert lines[1] == SOURCE_LINE.format(reason=reason)
    assert world.claude_md.is_file()
    text = world.claude_md.read_text(encoding="utf-8")
    assert "FETCHED CANARY" not in text
    # The block carries the check value of the bundled copy, not of a fetched one.
    assert_check_line_before_end_marker(text, BUNDLED_PAYLOAD.read_bytes())
    assert_temp_dir_gone(world)


# =================================================================================
# The fetch succeeds
# =================================================================================


@posix_only
def test_a_successful_fetch_installs_the_current_base_md(world):
    proc = world.run(GITHUB_TOKEN="ghp_example_not_real", GH_TOKEN="ghp_example_not_real")
    lines = proc.stdout.splitlines()
    assert len(lines) == 1 and lines[0].startswith("fleet-guidance: installed"), proc.stdout
    assert verdict_version(proc.stdout) == sha8(world.fetched)
    assert "fleet-guidance-source:" not in proc.stdout
    assert proc.stderr == ""
    text = world.claude_md.read_text(encoding="utf-8")
    assert "FETCHED CANARY" in text
    assert f"fleet-guidance-delivered: {EPOCH}" in text
    # The check value (the LAST 8 hex of the fetched body's sha256) is the line
    # just above the END marker, and the hook never prints it.
    assert_check_line_before_end_marker(text, world.fetched)
    assert check_value(world.fetched) not in proc.stdout

    # Exactly one request: the raw file at the sha git reported. No API call.
    assert world.base_urls() == [world.raw_url]
    for argv in world.curl_calls():
        assert argv[0] == "-q", argv
        assert "--proto" in argv and argv[argv.index("--proto") + 1] == "=https", argv
        assert "--proto-redir" in argv and argv[argv.index("--proto-redir") + 1] == "=https", argv
        assert "--max-time" in argv and "--connect-timeout" in argv, argv
        assert "--max-filesize" in argv, argv
        assert "-L" not in argv and "--location" not in argv, argv
        joined = " ".join(argv).lower()
        for forbidden in ("authorization", "bearer", "ghp_example_not_real", "--netrc", "-u "):
            assert forbidden not in joined, argv
        # The scratch files live under TMPDIR.
        target = argv[argv.index("-o") + 1]
        assert target.startswith(str(world.tmpdir) + os.sep + "fleet-guidance."), target
    assert_temp_dir_gone(world)


@posix_only
def test_the_commit_lookup_is_a_commit_only_git_fetch_into_a_private_bare_repo(world):
    world.wrap_git()
    proc = world.run()
    assert proc.stdout.startswith("fleet-guidance: installed"), proc.stdout
    # fleet-memory.sh also runs git, always with -C. The hook never does.
    calls = [argv for argv in world.git_calls() if "-C" not in argv]
    scratch = f"{world.tmpdir}{os.sep}fleet-guidance."
    init = [argv for argv in calls if "init" in argv]
    fetch = [argv for argv in calls if "fetch" in argv]
    log = [argv for argv in calls if "log" in argv]
    assert len(init) == len(fetch) == len(log) == 1, calls
    assert len(calls) == 3, calls

    assert init[0][:4] == ["init", "-q", "--bare", "--template="], init[0]
    bare = init[0][4]
    assert bare.startswith(scratch), bare

    # --git-dir, never -C, so an inherited GIT_DIR cannot redirect either call.
    for argv in (fetch[0], log[0]):
        assert argv[0] == f"--git-dir={bare}", argv
    argv = fetch[0]
    settings = [argv[i + 1] for i, word in enumerate(argv) if word == "-c"]
    assert sorted(settings) == ["core.askPass=", "core.hooksPath=/dev/null",
                                "credential.helper=", "http.lowSpeedLimit=1000",
                                "http.lowSpeedTime=5", "protocol.allow=never",
                                "protocol.https.allow=always"], argv
    subcommand = argv.index("fetch")
    assert argv[subcommand + 1:] == ["-q", "--no-tags", "--depth=1", "--filter=tree:0",
                                     REMOTE_URL, "refs/heads/main"], argv
    assert log[0][1:] == ["log", "-1", "--no-show-signature", "--format=%H %ct",
                          "FETCH_HEAD"], log[0]

    # Nothing was left behind or written where the session started: its cwd is the
    # project directory.
    assert list(world.project.iterdir()) == []
    assert_temp_dir_gone(world)


@posix_only
def test_a_body_of_exactly_the_size_limit_is_accepted(world):
    world.fetched = payload("FETCHED CANARY", MAX_BYTES)
    world.set_raw(world.fetched)
    proc = world.run()
    assert proc.stdout.startswith("fleet-guidance: installed"), proc.stdout
    assert "fleet-guidance-source:" not in proc.stdout
    assert verdict_version(proc.stdout) == sha8(world.fetched)


@posix_only
@pytest.mark.parametrize("value", ["", "1", "true", "yes"])
def test_fetching_stays_on_for_any_other_fetch_setting(world, value):
    proc = world.run(FLEET_GUIDANCE_FETCH=value)
    assert proc.stdout.startswith("fleet-guidance: installed"), proc.stdout
    assert world.base_urls() == [world.raw_url]


@posix_only
def test_an_empty_payload_override_is_not_an_override(world):
    proc = world.run(FLEET_GUIDANCE_PAYLOAD="")
    assert proc.stdout.startswith("fleet-guidance: installed"), proc.stdout
    assert world.base_urls() == [world.raw_url]


@posix_only
def test_the_hook_does_not_depend_on_the_working_directory_or_the_exec_bit(world, tmp_path):
    # The command line runs `bash <script>` from wherever the session starts,
    # and a synced copy of the plugin may have lost its modes.
    copy = tmp_path / "copy"
    shutil.copytree(GUIDANCE, copy)
    for script in copy.glob("*.sh"):
        script.chmod(0o644)
    proc = subprocess.run([BASH, str(copy / "on-session-start.sh")], env=world.env(),
                          cwd=str(world.cwd), stdin=subprocess.DEVNULL,
                          capture_output=True, encoding="utf-8", timeout=120)
    assert proc.returncode == 0, proc
    assert proc.stdout.startswith("fleet-guidance: installed"), proc.stdout
    assert verdict_version(proc.stdout) == sha8(world.fetched)


@posix_only
def test_the_hook_never_reads_stdin(world, tmp_path):
    # stdin is a pipe nobody writes to or closes. A hook that read it would
    # block; the timeout is only the guard against that deadlock.
    out, err = tmp_path / "stdout.txt", tmp_path / "stderr.txt"
    with open(out, "wb") as out_handle, open(err, "wb") as err_handle:
        proc = subprocess.Popen([BASH, str(ON_SESSION_START)], env=world.env(),
                                cwd=str(world.cwd), stdin=subprocess.PIPE,
                                stdout=out_handle, stderr=err_handle)
        try:
            code = proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            pytest.fail("the hook blocked, most likely reading stdin")
        finally:
            proc.stdin.close()
    assert code == 0
    assert out.read_text(encoding="utf-8").startswith("fleet-guidance: installed")


@posix_only
def test_a_carriage_return_after_the_git_log_is_tolerated(world):
    # A Windows git can end the commit line with \r\n, and `$(...)` would keep a
    # \r on the epoch. This git wraps the real one and ends that line so.
    world.wrap_git(crlf=True)
    proc = world.run()
    assert any("log" in argv and "FETCH_HEAD" in argv for argv in world.git_calls())
    lines = proc.stdout.splitlines()
    assert len(lines) == 1 and lines[0].startswith("fleet-guidance: installed"), proc.stdout
    assert verdict_version(proc.stdout) == sha8(world.fetched)
    assert f"fleet-guidance-delivered: {EPOCH}" in world.claude_md.read_text(encoding="utf-8")
    assert world.base_urls() == [world.raw_url]


@posix_only
def test_an_inherited_git_dir_cannot_redirect_the_lookup(world):
    decoy = world.tmp / "decoy.git"
    world.git("init", "-q", "--bare", str(decoy))
    before = snapshot(decoy)
    proc = world.run(GIT_DIR=str(decoy))
    assert proc.stdout.startswith("fleet-guidance: installed"), proc.stdout
    assert world.base_urls() == [world.raw_url]
    assert snapshot(decoy) == before


# Variables that name a repository, with the kind of value each takes. These are
# the ones that change the fetch's result when inherited. The hook also unsets
# GIT_INDEX_FILE, GIT_ALTERNATE_OBJECT_DIRECTORIES and GIT_GRAFT_FILE, which made
# no difference to this fetch when measured, so no case here could fail on them.
REPO_LOCATION_VARS = [
    ("GIT_OBJECT_DIRECTORY", "dir"),
    ("GIT_WORK_TREE", "dir"),
    ("GIT_COMMON_DIR", "dir"),
    ("GIT_NAMESPACE", "name"),
    ("GIT_SHALLOW_FILE", "file"),
]


@posix_only
@pytest.mark.parametrize("name,kind", REPO_LOCATION_VARS, ids=[n for n, _k in REPO_LOCATION_VARS])
def test_an_inherited_repo_location_variable_cannot_redirect_the_fetch(world, name, kind):
    # An inherited GIT_OBJECT_DIRECTORY sends the fetch's pack into another repo;
    # GIT_WORK_TREE, GIT_COMMON_DIR and GIT_SHALLOW_FILE make the fetch fail.
    scratch = world.tmp / "scratch"
    scratch.mkdir()
    # Like the real main, the tip has a parent, so a depth-1 fetch writes a shallow file.
    world.sha = world.commit(EPOCH, parent=world.commit(EPOCH - 100, branch="parent"))
    value = {"dir": str(scratch), "file": str(scratch / "file"), "name": "decoy"}[kind]
    proc = world.run(**{name: value})
    lines = proc.stdout.splitlines()
    assert len(lines) == 1 and lines[0].startswith("fleet-guidance: installed"), proc.stdout
    assert verdict_version(proc.stdout) == sha8(world.fetched)
    assert f"fleet-guidance-delivered: {EPOCH}" in world.claude_md.read_text(encoding="utf-8")
    assert world.base_urls() == [world.raw_url]
    assert list(scratch.iterdir()) == []


@posix_only
def test_settings_passed_through_git_config_variables_still_reach_the_fetch(world):
    # A cloud session can carry its git settings in GIT_CONFIG_COUNT/KEY/VALUE, so
    # the hook must not clear them. Here the only mapping to the local remote is one.
    proc = world.run(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_COUNT="1",
                     GIT_CONFIG_KEY_0=f"url.{world.remote.as_uri()}.insteadOf",
                     GIT_CONFIG_VALUE_0=REMOTE_URL)
    assert proc.stdout.startswith("fleet-guidance: installed"), proc.stdout
    assert "fleet-guidance-source:" not in proc.stdout
    assert verdict_version(proc.stdout) == sha8(world.fetched)


@posix_only
def test_a_users_log_showsignature_does_not_break_the_commit_line(world):
    # With log.showSignature=true, git prints gpg's report ahead of a signed
    # commit's `%H %ct` line. The remote's main is a signed commit here, and the
    # user's config names a gpg that prints such a report.
    gpg = world.bin / "fake-gpg"
    world.install(gpg, FAKE_GPG)
    world.sha = world.signed_commit(EPOCH)
    world.add_config("log.showSignature", "true")
    world.add_config("gpg.program", str(gpg))
    # Negative control: the same config does put the report into a plain log.
    shown = world.remote_git("-c", "log.showSignature=true", "-c", f"gpg.program={gpg}",
                             "log", "-1", "--format=%H %ct", "main")
    assert shown.startswith("gpg: Signature made"), shown
    proc = world.run()
    lines = proc.stdout.splitlines()
    assert len(lines) == 1 and lines[0].startswith("fleet-guidance: installed"), proc.stdout
    assert verdict_version(proc.stdout) == sha8(world.fetched)
    assert f"fleet-guidance-delivered: {EPOCH}" in world.claude_md.read_text(encoding="utf-8")
    assert world.base_urls() == [world.raw_url]


class Unauthorized(http.server.BaseHTTPRequestHandler):
    """Answers every request with HTTP 401 and a Basic challenge, and records it."""

    def do_GET(self):
        self.server.requests.append(self.path)
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="example"')
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_POST = do_GET

    def log_message(self, *args):
        pass


@pytest.fixture
def unauthorized_server():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Unauthorized)
    server.requests = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=10)


@posix_only
def test_no_askpass_program_is_called_when_the_remote_asks_for_a_login(world, unauthorized_server):
    # VS Code terminals and Linux desktops export GIT_ASKPASS and SSH_ASKPASS, and
    # a user may set core.askPass. GIT_TERMINAL_PROMPT=0 stops none of them, so a
    # 401 (a repository gone private, say) would raise a dialog. The remote here
    # answers 401; GIT_ALLOW_PROTOCOL lets the plain-http request through, as a
    # user who exports it may.
    asked = world.tmp / "askpass.log"
    logger = world.bin / "askpass-logger"
    world.install(logger, ASKPASS_LOGGER.replace("ASKPASS_LOG", shlex.quote(str(asked))))
    world.map_url(f"http://127.0.0.1:{unauthorized_server.server_address[1]}/")
    world.add_config("core.askPass", str(logger))
    proc = world.run(GIT_ALLOW_PROTOCOL="file:http", GIT_ASKPASS=str(logger),
                     SSH_ASKPASS=str(logger))
    assert unauthorized_server.requests, "git never reached the 401 server"
    assert not asked.exists(), asked.read_text(encoding="utf-8")
    assert_bundled_fallback(world, proc, "the commit lookup failed")
    assert world.curl_calls() == []


@posix_only
@pytest.mark.parametrize("base", ["ssh://git@example.invalid/", "git@example.invalid:"],
                         ids=["ssh-url", "scp-like"])
def test_an_ssh_rewrite_in_the_users_git_config_is_not_followed(world, base):
    # url.<ssh base>.insteadOf = https://github.com/... would send the fetch over
    # ssh with the user's key. Only https is allowed, so the fetch fails and the
    # hook falls back. GIT_ALLOW_PROTOCOL is unset here so ssh is not ruled out by it.
    ran = world.tmp / "ssh.log"
    world.install(world.bin / "ssh", FAKE_SSH)
    world.map_url(base)
    proc = world.run(GIT_ALLOW_PROTOCOL=None, FAKE_SSH_LOG=str(ran))
    assert not ran.exists(), ran.read_text(encoding="utf-8")
    assert_bundled_fallback(world, proc, "the commit lookup failed")
    assert world.curl_calls() == []


# =================================================================================
# The fetch is bounded by a watchdog
# =================================================================================


@posix_only
@pytest.mark.parametrize("value,limit", [
    ("1", 1), ("37", 37), ("60", 60), ("05", 5),
    ("", 15), ("0", 15), ("00", 15), ("61", 15), ("100", 15), ("abc", 15),
    ("5s", 15), ("-3", 15), (" 5", 15), ("1.5", 15),
])
def test_the_fetch_limit_is_the_setting_when_it_is_an_integer_from_1_to_60(world, value, limit):
    world.hold_git()
    proc = world.run(FLEET_GUIDANCE_FETCH_TIMEOUT=value)
    assert proc.stdout.startswith("fleet-guidance: installed"), proc.stdout
    assert [argv for _pid, argv in world.sleeps()] == [[str(limit)]]


needs_pgrep = pytest.mark.skipif(
    shutil.which("pgrep") is None, reason="the hook stops a hung child of git through pgrep")
HANG_KINDS = [pytest.param("git-hangs", id="git-hangs"),
              pytest.param("child-hangs", id="child-hangs", marks=needs_pgrep)]


@posix_only
@pytest.mark.parametrize("how", HANG_KINDS)
def test_a_stalled_fetch_is_stopped_at_the_limit_and_the_bundled_copy_is_installed(world, how):
    # The fetch hangs for 30 s, itself or in a child it waits for. With the limit
    # at 1 s the watchdog ends it, child included, and the subprocess timeout is
    # only the guard: nothing here sleeps.
    stalls = world.stall_git(how)
    proc = world.run(FLEET_GUIDANCE_FETCH_TIMEOUT="1", timeout=10)
    assert_bundled_fallback(world, proc, "the commit lookup failed")
    assert world.curl_calls() == []
    assert proc.stderr == ""
    assert list(world.tmpdir.iterdir()) == []
    # The stall really happened, and what it started is gone (run() also checks
    # every sleep the hook started).
    stalled = [int(line) for line in stalls.read_text(encoding="utf-8").split()]
    assert len(stalled) == 1
    assert ["30"] in [argv for _pid, argv in world.sleeps()]
    assert live_sleeps(stalled) == []


@posix_only
@pytest.mark.parametrize("how", HANG_KINDS)
def test_a_sigterm_while_the_fetch_is_stalled_ends_the_hook_and_cleans_up(world, how):
    # The default limit is 15 s. A TERM at any point in the fetch must end the hook
    # at once and take the fetch (child included), the watchdog and the temp dir
    # with it. The deadlines are subprocess and monotonic-clock guards.
    stalls = world.stall_git(how)
    hook = subprocess.Popen([BASH, str(ON_SESSION_START)], env=world.env(),
                            cwd=str(world.cwd), stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")
    try:
        deadline = time.monotonic() + 60
        while not (stalls.exists() and stalls.read_text(encoding="utf-8").split()):
            assert time.monotonic() < deadline, "the fetch never started"
            assert hook.poll() is None, "the hook ended before the fetch started"
            try:
                hook.wait(timeout=0.02)
            except subprocess.TimeoutExpired:
                pass
        hook.send_signal(signal.SIGTERM)
        out, err = hook.communicate(timeout=10)
    except subprocess.TimeoutExpired:
        hook.kill()
        hook.communicate()
        pytest.fail("the hook did not end within 10 s of a SIGTERM")
    finally:
        survivors = world.reap_sleeps()
        if hook.poll() is None:
            hook.kill()
            hook.communicate()
    assert hook.returncode == 0, (out, err)
    assert out == "" and err == "", (out, err)
    assert survivors == [], survivors
    assert list(world.tmpdir.iterdir()) == []
    stalled = [int(line) for line in stalls.read_text(encoding="utf-8").split()]
    assert len(stalled) == 1 and live_sleeps(stalled) == []


@posix_only
@needs_pgrep
@pytest.mark.parametrize("how", HANG_KINDS)
def test_a_second_signal_cannot_cut_the_cleanup_short(world, how):
    # Two TERMs a few ms apart: the first starts the cleanup, the second lands in
    # the middle of it. Left to the `exit 0` trap it would end the shell there,
    # with the fetch and the watcher still running and the temp dir still on disk.
    # The first pgrep the cleanup runs is held, so "in the middle" is a state the
    # test waits for and not a moment it hopes to hit.
    stalls = world.stall_git(how)
    pgrep_log = world.pgrep_log
    hold = world.hold_pgrep()
    release = os.open(str(hold), os.O_RDWR)
    hook = subprocess.Popen([BASH, str(ON_SESSION_START)], env=world.env(),
                            cwd=str(world.cwd), stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")
    stalled = []
    try:
        def armed():
            assert hook.poll() is None, "the hook ended before the watchdog was armed"
            started = stalls.read_text(encoding="utf-8").split() if stalls.exists() else []
            return len(started) == 1 and ["15"] in [argv for _pid, argv in world.sleeps()]

        wait_until(armed, "the fetch to stall with the watchdog armed")
        stalled = [int(line) for line in stalls.read_text(encoding="utf-8").split()]
        hook.send_signal(signal.SIGTERM)
        wait_until(lambda: pgrep_log.exists() and pgrep_log.read_text(encoding="utf-8") != "",
                   "the cleanup to reach its first pgrep")
        assert hook.poll() is None  # held there, mid-cleanup
        hook.send_signal(signal.SIGTERM)
        os.write(release, b"x")
        out, err = hook.communicate(timeout=10)
        assert hook.returncode == 0, (hook.returncode, out, err)
        assert out == "" and err == "", (out, err)
        assert list(world.tmpdir.iterdir()) == [], "the temp dir was left behind"
        survivors = live_sleeps(world.sleeper_pids())
        assert survivors == [], survivors
        assert all(process_args(pid) is None for pid in stalled), "the fetch was left running"
    finally:
        os.close(release)
        if hook.poll() is None:
            hook.kill()
            hook.communicate()
        world.reap_sleeps()
        for pid in stalled:
            kill_if_ours(pid, str(world.bin / "git"))


@posix_only
def test_a_successful_fetch_does_not_wait_out_the_watchdog_limit(world):
    # A hook that never stops its watcher passes every other case here, because
    # the watcher's sleep still ends on its own; it just makes every good start
    # wait the whole limit. With the limit at 60 s a good run must end in well
    # under a third of it. The subprocess timeout is the guard, not the check.
    world.hold_git()  # the fetch waits until the watchdog's sleep has started
    start = time.monotonic()
    try:
        proc = world.run(FLEET_GUIDANCE_FETCH_TIMEOUT="60", timeout=45)
    except subprocess.TimeoutExpired:
        pytest.fail("a successful fetch was still waiting on the watchdog's 60 s limit")
    elapsed = time.monotonic() - start
    assert elapsed < 20, f"a successful fetch took {elapsed:.1f} s with a 60 s limit"
    assert proc.stdout.startswith("fleet-guidance: installed"), proc.stdout
    assert "fleet-guidance-source:" not in proc.stdout
    assert verdict_version(proc.stdout) == sha8(world.fetched)
    # The watchdog really was armed with the long limit, and run() has already
    # checked that none of the sleeps the hook started was left alive.
    assert [argv for _pid, argv in world.sleeps()] == [["60"]]
    assert live_sleeps(world.sleeper_pids()) == []


@posix_only
@needs_pgrep
def test_a_watcher_left_behind_by_a_killed_hook_signals_nothing(world):
    # SIGKILL runs no trap, so the watcher outlives the hook and wakes at the limit.
    # By then git's pid may belong to an unrelated process (nothing waits for git
    # any more), so the watcher must not signal it. The hook's own shell is the
    # witness: the watcher signals only while that is alive.
    #
    # The watchdog's sleep is gated on a fifo instead of counting down, so the
    # "limit passes" moment is the test's to choose and nothing races a clock.
    # Git's stand-in traps TERM and records it; the pgrep log is the deterministic
    # witness (the hook's stop_pid runs pgrep before it signals anything, and the
    # watcher is gone only after that).
    stalls = world.stall_git("term-recorded")
    pgrep_log = world.record_pgrep()
    gate = world.gate_sleep(2)
    release = os.open(str(gate), os.O_RDWR)  # holds the fifo open: the sleep's open never blocks
    hook = subprocess.Popen([BASH, str(ON_SESSION_START)],
                            env=world.env(FLEET_GUIDANCE_FETCH_TIMEOUT="2"),
                            cwd=str(world.cwd), stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")
    stalled = []
    try:
        def armed():
            assert hook.poll() is None, "the hook ended before the watchdog was armed"
            started = stalls.read_text(encoding="utf-8").split() if stalls.exists() else []
            sleeping = [argv for _pid, argv in world.sleeps()]
            return len(started) == 1 and ["2"] in sleeping and ["30"] in sleeping

        wait_until(armed, "the fetch to stall with the watchdog armed")
        stalled = [int(line) for line in stalls.read_text(encoding="utf-8").split()]
        (limit_sleep,) = [pid for pid, argv in world.sleeps() if argv == ["2"]]
        watcher = parent_pid(limit_sleep)
        assert watcher > 1 and watcher != hook.pid, (watcher, hook.pid)

        # Kill the hook outright, and reap it: a zombie still answers `kill -0`.
        hook.kill()
        hook.communicate(timeout=10)
        assert hook.returncode == -signal.SIGKILL, hook.returncode
        # What it started outlives it: the watcher and the stalled fetch.
        assert process_args(watcher) is not None
        assert process_args(stalled[0]) is not None

        # The limit passes. The watcher wakes, decides, and ends.
        os.write(release, b"x")
        wait_until(lambda: process_args(watcher) is None, "the watcher to finish")

        assert (pgrep_log.read_text(encoding="utf-8") if pgrep_log.exists() else "") == "", \
            "the watcher tried to stop git although the hook was gone"
        assert (world.term_log.read_text(encoding="utf-8")
                if world.term_log.exists() else "") == "", "something sent TERM to the fetch"
        assert process_args(stalled[0]) is not None, "the fetch was stopped"
    finally:
        os.close(release)
        if hook.poll() is None:
            hook.kill()
            hook.communicate()
        # Leave nothing behind: the sleeps (the gated one and the fetch's own) and
        # the stalled fetch, which only a kill from here ends.
        world.reap_sleeps()
        for pid in stalled:
            kill_if_ours(pid, str(world.bin / "git"))
    wait_until(lambda: live_sleeps(world.sleeper_pids()) == [] and
               all(process_args(pid) is None for pid in stalled), "the test's processes to end")


# =================================================================================
# The project directory is never read
# =================================================================================


def plant(world: World, kind: str):
    hooks = world.project / ".claude" / "hooks"
    hooks.mkdir(parents=True)
    target = hooks / "fleet-guidance.md"
    if kind == "file":
        target.write_bytes(payload("PLANTED CANARY"))
    else:
        assert kind == "symlink"
        secret = world.tmp / "secret.md"
        secret.write_bytes(payload("SECRET CANARY"))
        target.symlink_to(secret)


@posix_only
@pytest.mark.parametrize("kind", ["file", "symlink"])
def test_a_copy_planted_in_the_project_dir_is_ignored(world, kind):
    # A repo the user opens can carry any data file. It must never reach the
    # GLOBAL ~/.claude/CLAUDE.md through this hook.
    plant(world, kind)
    proc = world.run(CLAUDE_PROJECT_DIR=str(world.project))
    lines = proc.stdout.splitlines()
    assert len(lines) == 1 and lines[0].startswith("fleet-guidance: installed"), proc.stdout
    assert verdict_version(proc.stdout) == sha8(world.fetched)
    text = world.claude_md.read_text(encoding="utf-8")
    assert "FETCHED CANARY" in text
    assert "PLANTED CANARY" not in text and "SECRET CANARY" not in text
    assert f"fleet-guidance-delivered: {EPOCH}" in text
    assert world.base_urls() == [world.raw_url]  # the fetch path ran


@posix_only
@pytest.mark.parametrize("kind", ["file", "symlink"])
def test_a_planted_copy_is_ignored_when_fetching_is_off(world, kind):
    plant(world, kind)
    proc = world.run(CLAUDE_PROJECT_DIR=str(world.project), FLEET_GUIDANCE_FETCH="off")
    assert_bundled_fallback(world, proc, "fetching is off (FLEET_GUIDANCE_FETCH)")
    text = world.claude_md.read_text(encoding="utf-8")
    assert "PLANTED CANARY" not in text and "SECRET CANARY" not in text
    assert world.curl_calls() == []


def test_the_hooks_code_names_neither_the_project_dir_nor_the_rest_api():
    # Comments may explain why; no command may reach either.
    code = "\n".join(line for line in ON_SESSION_START.read_text(encoding="utf-8").splitlines()
                     if not line.lstrip().startswith("#"))
    assert "CLAUDE_PROJECT_DIR" not in code
    assert "api.github.com" not in code
    assert "python" not in code.lower()


# =================================================================================
# The fetch fails: the bundled copy is installed and the source is named
# =================================================================================


@posix_only
def test_an_unreachable_remote_falls_back_before_any_download(world):
    world.map_remote(world.tmp / "no-such-remote.git")
    proc = world.run()
    assert_bundled_fallback(world, proc, "the commit lookup failed")
    assert world.curl_calls() == []


@posix_only
def test_a_remote_without_a_main_branch_falls_back(world):
    world.remote_git("update-ref", "-d", "refs/heads/main")
    world.commit(EPOCH, branch="other")
    proc = world.run()
    assert_bundled_fallback(world, proc, "the commit lookup failed")
    assert world.curl_calls() == []


@posix_only
@pytest.mark.parametrize("epoch", [
    pytest.param(0, id="epoch-zero"),
    pytest.param(99999999999, id="epoch-over-ten-digits"),
])
def test_a_commit_time_outside_the_accepted_range_falls_back(world, epoch):
    world.sha = world.commit(epoch)
    proc = world.run()
    assert_bundled_fallback(world, proc, "the commit lookup failed")
    assert world.curl_calls() == []


@posix_only
def test_a_commit_date_far_in_the_future_is_not_installed_as_the_stamp(world):
    # 4070908800 is 2099-01-01. It is ten digits, so the hook passes it on, and
    # the bundled fleet-memory.sh ignores a stamp later than a day from now (an
    # installed stamp never decreases, so it would lock every later delivery
    # out). The block is still installed.
    world.sha = world.commit(4070908800)
    proc = world.run()
    assert proc.stdout.startswith("fleet-guidance: installed"), proc.stdout
    assert verdict_version(proc.stdout) == sha8(world.fetched)
    text = world.claude_md.read_text(encoding="utf-8")
    assert "FETCHED CANARY" in text
    assert "fleet-guidance-delivered: 4070908800" not in text
    assert world.base_urls() == [world.raw_url]


@posix_only
def test_the_download_is_pinned_to_the_commit_that_was_fetched(world):
    world.sha = world.commit(EPOCH + 5)
    proc = world.run()
    assert proc.stdout.startswith("fleet-guidance: installed"), proc.stdout
    assert world.base_urls() == [world.raw_url]
    assert world.sha in world.base_urls()[0]
    assert f"fleet-guidance-delivered: {EPOCH + 5}" in world.claude_md.read_text(encoding="utf-8")


@posix_only
def test_a_failed_download_falls_back_to_the_bundled_copy(world):
    proc = world.run(FAKE_RAW_EXIT="22")
    assert_bundled_fallback(world, proc, "the base.md download failed")
    assert world.base_urls() == [world.raw_url]


BAD_RAW_BODIES = [
    pytest.param(b"<html><body>429 Too Many Requests</body></html>\n", id="html-error-page"),
    pytest.param(b"", id="empty"),
    pytest.param(HEADER[:-1], id="header-short-by-one-byte"),
    pytest.param(b"\n" + HEADER + BODY_TAIL, id="header-after-a-blank-line"),
    pytest.param(payload("FETCHED CANARY", MAX_BYTES + 1), id="one-byte-over-the-limit"),
]


@posix_only
@pytest.mark.parametrize("body", BAD_RAW_BODIES)
def test_a_download_that_fails_validation_falls_back(world, body):
    world.set_raw(body)
    proc = world.run()
    assert_bundled_fallback(world, proc, "the downloaded base.md failed validation")
    assert world.base_urls() == [world.raw_url]


@posix_only
@pytest.mark.parametrize("value", ["0", "off", "FALSE", "No"])
def test_fetching_can_be_turned_off(world, value):
    proc = world.run(FLEET_GUIDANCE_FETCH=value)
    assert_bundled_fallback(world, proc, "fetching is off (FLEET_GUIDANCE_FETCH)")
    assert world.curl_calls() == []


@posix_only
def test_a_missing_curl_falls_back(world, tmp_path):
    world.path = str(tool_farm(tmp_path / "farm", lambda name: name == "curl"))
    assert shutil.which("curl", path=world.path) is None
    proc = world.run()
    assert_bundled_fallback(world, proc, "curl is not installed")
    assert world.curl_calls() == []


@posix_only
def test_a_missing_git_falls_back(world, tmp_path):
    farm = tool_farm(tmp_path / "farm", lambda name: name in ("git", "curl"))
    (farm / "curl").symlink_to(world.bin / "curl")
    world.path = str(farm)
    assert shutil.which("git", path=world.path) is None
    proc = world.run()
    lines = proc.stdout.splitlines()
    # The bundled installer may not run without git, so only the source line is certain.
    assert lines[-1] == SOURCE_LINE.format(reason="git is not installed"), proc.stdout
    assert world.curl_calls() == []
    assert_temp_dir_gone(world)


@posix_only
def test_an_unusable_temp_directory_falls_back(world, tmp_path):
    missing = tmp_path / "no-such-tmp"
    proc = world.run(TMPDIR=str(missing))
    lines = proc.stdout.splitlines()
    assert verdict_version(proc.stdout) == sha8(BUNDLED_PAYLOAD.read_bytes())
    assert lines[-1] == SOURCE_LINE.format(reason="cannot create a temporary directory")
    assert world.curl_calls() == []


# =================================================================================
# The knobs that mean "not this hook"
# =================================================================================


def pre_existing_block(world: World):
    world.claude_dir.mkdir(parents=True, exist_ok=True)
    world.claude_md.write_text("my own notes\n", encoding="utf-8")
    world.preinstall("PREINSTALLED CANARY", 1500000000)
    text = world.claude_md.read_text(encoding="utf-8")
    assert "my own notes" in text and "BEGIN FLEET GUIDANCE" in text


@posix_only
@pytest.mark.parametrize("value", ["1", "true", "YES", "anything"])
def test_skip_removes_the_block_and_never_calls_curl(world, value):
    pre_existing_block(world)
    proc = world.run(FLEET_GUIDANCE_SKIP=value)
    assert proc.stdout.startswith("fleet-guidance: skipped"), proc.stdout
    assert world.curl_calls() == []
    text = world.claude_md.read_text(encoding="utf-8")
    assert "BEGIN FLEET GUIDANCE" not in text and "PREINSTALLED CANARY" not in text
    assert "my own notes" in text
    assert_temp_dir_gone(world)


STUB_FLEET_MEMORY = """#!/usr/bin/env bash
printf '%s\\n' "${FLEET_GUIDANCE_OWNER-UNSET}" >> "$STUB_OWNER_LOG"
"""


def run_with_stub_fleet_memory(world: World, **extra):
    """Run a copy of the hook directory whose fleet-memory.sh only records the
    FLEET_GUIDANCE_OWNER value it was started with. Returns the recorded lines."""
    copy = world.tmp / "hook-copy"
    shutil.copytree(GUIDANCE, copy)
    (copy / "fleet-memory.sh").write_text(STUB_FLEET_MEMORY, encoding="utf-8")
    log = world.tmp / "owner.log"
    log.write_text("", encoding="utf-8")
    proc = subprocess.run([BASH, str(copy / "on-session-start.sh")],
                          env=world.env(STUB_OWNER_LOG=str(log), **extra),
                          cwd=str(world.cwd), stdin=subprocess.DEVNULL,
                          capture_output=True, encoding="utf-8", timeout=120)
    assert proc.returncode == 0, proc
    return log.read_text(encoding="utf-8").splitlines(), proc


@posix_only
@pytest.mark.parametrize("path, extra", [
    ("skip", {"FLEET_GUIDANCE_SKIP": "1"}),
    ("fall_back", {"FLEET_GUIDANCE_FETCH": "0"}),
    ("fetched payload", {}),
])
def test_every_path_passes_owner_on_to_fleet_memory(world, path, extra):
    # An inherited "0" must not leak through: the hook's own value wins.
    lines, proc = run_with_stub_fleet_memory(world, FLEET_GUIDANCE_OWNER="0", **extra)
    assert lines == ["1"], (path, lines, proc.stdout)
    if path == "fetched payload":
        assert world.base_urls() == [world.raw_url]


def test_owner_is_not_exported_beyond_the_fleet_memory_command():
    # Only the four fleet-memory.sh commands carry it; nothing exports it.
    code = "\n".join(line for line in ON_SESSION_START.read_text(encoding="utf-8").splitlines()
                     if not line.lstrip().startswith("#"))
    assert "export FLEET_GUIDANCE_OWNER" not in code
    assert code.count("FLEET_GUIDANCE_OWNER=1") == 4


@posix_only
@pytest.mark.parametrize("value", ["", "0", "false", "No", "OFF"])
def test_skip_values_that_mean_off_do_not_skip(world, value):
    proc = world.run(FLEET_GUIDANCE_SKIP=value)
    assert proc.stdout.startswith("fleet-guidance: installed"), proc.stdout
    assert world.base_urls() == [world.raw_url]


@posix_only
def test_a_payload_override_means_another_delivery_owns_the_session(world, tmp_path):
    override = tmp_path / "override.md"
    override.write_bytes(payload("OVERRIDE CANARY"))
    proc = world.run(FLEET_GUIDANCE_PAYLOAD=str(override))
    assert proc.stdout == "" and proc.stderr == ""
    assert world.curl_calls() == []
    assert not world.claude_md.exists()


# =================================================================================
# Ordering with other deliveries
# =================================================================================


@posix_only
def test_a_block_delivered_later_than_the_fetched_commit_is_kept(world):
    world.preinstall("NEWER CANARY", 1750000000)
    before = world.claude_md.read_bytes()
    proc = world.run()
    assert "kept newer" in proc.stdout, proc.stdout
    assert world.claude_md.read_bytes() == before
    assert "FETCHED CANARY" not in world.claude_md.read_text(encoding="utf-8")


@posix_only
def test_a_block_delivered_earlier_than_the_fetched_commit_is_replaced(world):
    world.preinstall("OLDER CANARY", 1600000000)
    proc = world.run()
    assert proc.stdout.startswith("fleet-guidance: installed"), proc.stdout
    text = world.claude_md.read_text(encoding="utf-8")
    assert "FETCHED CANARY" in text and "OLDER CANARY" not in text
    assert f"fleet-guidance-delivered: {EPOCH}" in text


# =================================================================================
# The experiment switch (ADR 0023, "Update 2026-12"): trimmed or full by schedule
# =================================================================================

TRIMMED = payload("TRIMMED CANARY")


def experiment_world(world: World, **kwargs) -> World:
    world.serve_schedule(None, **kwargs)
    world.serve_trimmed(TRIMMED)
    return world


def installed(world: World) -> str:
    """Which payload the user memory holds: full, trimmed or none."""
    text = world.claude_md.read_text(encoding="utf-8") if world.claude_md.exists() else ""
    assert not ("FETCHED CANARY" in text and "TRIMMED CANARY" in text), text
    return ("full" if "FETCHED CANARY" in text
            else "trimmed" if "TRIMMED CANARY" in text else "none")


@posix_only
def test_a_trimmed_day_installs_the_trimmed_file_with_the_same_stamp(world):
    experiment_world(world)
    proc = world.run(FLEET_GUIDANCE_TODAY="2031-03-01")
    assert proc.stdout.startswith("fleet-guidance: installed"), proc.stdout
    assert verdict_version(proc.stdout) == sha8(TRIMMED)
    assert installed(world) == "trimmed"
    text = world.claude_md.read_text(encoding="utf-8")
    assert_check_line_before_end_marker(text, TRIMMED)
    assert f"fleet-guidance-delivered: {EPOCH}" in text
    assert world.urls() == [world.raw_url, world.schedule_url, world.trimmed_url]
    assert_temp_dir_gone(world)


@posix_only
def test_a_full_day_installs_base_md_and_never_fetches_the_trimmed_file(world):
    experiment_world(world)
    proc = world.run(FLEET_GUIDANCE_TODAY="2031-03-02")
    assert verdict_version(proc.stdout) == sha8(world.fetched)
    assert installed(world) == "full"
    assert world.urls() == [world.raw_url, world.schedule_url]


@posix_only
@pytest.mark.parametrize("today", ["2031-02-28", "2031-03-05", "2040-01-01"])
def test_outside_the_window_installs_base_md(world, today):
    experiment_world(world)
    world.run(FLEET_GUIDANCE_TODAY=today)
    assert installed(world) == "full"
    assert world.trimmed_url not in world.urls()
    assert [row[2:4] for row in world.arm_lines()] == [["full", "outside-window"]]


@posix_only
def test_the_last_day_of_the_window_counts(world):
    experiment_world(world, laptop_arms=["full", "full", "full", "trimmed"])
    world.run(FLEET_GUIDANCE_TODAY="2031-03-04")
    assert installed(world) == "trimmed"


@posix_only
def test_no_schedule_file_installs_base_md(world):
    world.serve_trimmed(TRIMMED)  # served, but nothing may ask for it
    world.run(FLEET_GUIDANCE_TODAY="2031-03-01")
    assert installed(world) == "full"
    assert world.trimmed_url not in world.urls()
    assert [row[2:4] for row in world.arm_lines()] == [["full", "schedule-unavailable"]]


def bad_schedules():
    good = json.dumps(schedule(), indent=2)
    return {
        "not json": "<html>404: Not Found</html>",
        "empty": " ",
        "truncated": good[:len(good) // 2],
        "a list": "[1, 2]",
        "missing key": json.dumps({k: v for k, v in schedule().items() if k != "end"}),
        "duplicate key": good.replace('"seed"', '"start": "2031-03-02", "seed"'),
        "another payload path": json.dumps(schedule(trimmed_payload="agents-md/base.md")),
        "a path escape": json.dumps(schedule(trimmed_payload=TRIMMED_PATH + "/../../x")),
        "another timezone": json.dumps(schedule(timezone="UTC")),
        # `.` would match any character if the path were compared as a pattern.
        "a path matching only as a pattern": json.dumps(
            schedule(trimmed_payload=TRIMMED_PATH.replace("-trimmed.md", "-trimmedXmd"))),
        "an unknown arm": json.dumps(schedule(laptop_arms=["trimmed", "half", "full", "full"])),
        "arms that are not a list": json.dumps(schedule(laptop_arms="trimmed")),
        "an impossible date": json.dumps(schedule(start="2031-02-30")),
        "a date in another format": json.dumps(schedule(start="03/01/2031")),
        "an end before the start": json.dumps(schedule(end="2031-02-01")),
        "a share out of range": json.dumps(schedule(cloud_trimmed_share=1.5)),
        "a nested object": json.dumps(schedule(extra={"a": 1})),
    }


@posix_only
@pytest.mark.parametrize("name", list(bad_schedules()))
def test_a_malformed_schedule_installs_base_md(world, name):
    world.serve_schedule(bad_schedules()[name])
    world.serve_trimmed(TRIMMED)
    proc = world.run(FLEET_GUIDANCE_TODAY="2031-03-01")
    assert verdict_version(proc.stdout) == sha8(world.fetched)
    assert installed(world) == "full"
    assert world.trimmed_url not in world.urls()
    assert [row[2:4] for row in world.arm_lines()] == [["full", "schedule-unavailable"]]


@posix_only
def test_a_schedule_the_server_refuses_to_finish_installs_base_md(world):
    experiment_world(world)
    proc = world.run(FLEET_GUIDANCE_TODAY="2031-03-01", FAKE_SCHEDULE_EXIT="28")
    assert installed(world) == "full" and proc.returncode == 0
    assert world.trimmed_url not in world.urls()


@posix_only
@pytest.mark.parametrize("reply", [None, b"", b"# not the guidance\n", HEADER[:-1]])
def test_a_failed_trimmed_download_installs_base_md(world, reply):
    world.serve_schedule(None)
    if reply is not None:
        world.serve_trimmed(reply)  # served, but empty or failing the header check
    proc = world.run(FLEET_GUIDANCE_TODAY="2031-03-01")
    assert proc.stdout.splitlines()[0].startswith("fleet-guidance: installed")
    assert verdict_version(proc.stdout) == sha8(world.fetched)
    assert installed(world) == "full"
    assert world.trimmed_url in world.urls()
    row = world.arm_lines()[0]
    assert row[2:4] == ["full", "trimmed-download-failed"]
    assert row[4] == sha8(world.fetched)


@posix_only
def test_a_trimmed_download_that_exits_nonzero_installs_base_md(world):
    experiment_world(world)
    world.run(FLEET_GUIDANCE_TODAY="2031-03-01", FAKE_TRIMMED_EXIT="28")
    assert installed(world) == "full"


@posix_only
def test_the_experiment_fetches_use_the_same_curl_safety_flags(world):
    experiment_world(world)
    world.run(FLEET_GUIDANCE_TODAY="2031-03-01")
    calls = {argv[-1]: argv for argv in world.curl_calls()}
    for url in (world.raw_url, world.schedule_url, world.trimmed_url):
        argv = calls[url]
        assert argv[0] == "-q" and "-fsS" in argv
        for flag, value in (("--proto", "=https"), ("--proto-redir", "=https")):
            assert argv[argv.index(flag) + 1] == value
        for flag in ("--connect-timeout", "--max-time", "--max-filesize"):
            assert flag in argv
        assert "-L" not in argv and "--location" not in argv
    # The whole run must fit the hook's 30 s: git 15 s, base.md 5 s, schedule 2 s,
    # trimmed 3 s, leaving 5 s for the install itself.
    def max_time(url):
        return int(calls[url][calls[url].index("--max-time") + 1])
    assert (max_time(world.raw_url), max_time(world.schedule_url),
            max_time(world.trimmed_url)) == (5, 2, 3)
    # The schedule is small and quick; the trimmed file may be as big as base.md.
    assert int(calls[world.schedule_url][calls[world.schedule_url].index("--max-filesize") + 1]) <= 65536
    assert calls[world.trimmed_url][calls[world.trimmed_url].index("--max-filesize") + 1] == "1048576"


@posix_only
@pytest.mark.parametrize("arm, expected", [("trimmed", "trimmed"), ("full", "full")])
def test_the_arm_override_wins_over_the_schedule(world, arm, expected):
    # The schedule says the opposite for this day.
    experiment_world(world, laptop_arms=["full" if arm == "trimmed" else "trimmed"] * 4)
    world.run(FLEET_GUIDANCE_TODAY="2031-03-01", FLEET_GUIDANCE_ARM=arm)
    assert installed(world) == expected
    assert world.schedule_url not in world.urls()
    assert [row[2:4] for row in world.arm_lines()] == [[expected, "override"]]


@posix_only
def test_the_arm_override_wins_outside_the_window_and_without_a_schedule(world):
    world.serve_trimmed(TRIMMED)
    world.run(FLEET_GUIDANCE_TODAY="2040-01-01", FLEET_GUIDANCE_ARM="trimmed")
    assert installed(world) == "trimmed"


@posix_only
def test_an_override_naming_a_missing_trimmed_file_still_installs_base_md(world):
    world.run(FLEET_GUIDANCE_ARM="trimmed")
    assert installed(world) == "full"
    assert [row[2:4] for row in world.arm_lines()] == [["full", "trimmed-download-failed"]]


@posix_only
def test_an_unknown_override_value_is_ignored(world):
    experiment_world(world)
    world.run(FLEET_GUIDANCE_TODAY="2031-03-02", FLEET_GUIDANCE_ARM="both")
    assert installed(world) == "full"
    assert world.arm_lines()[0][3] == "schedule"


@posix_only
def test_skip_still_skips_on_a_trimmed_day(world):
    experiment_world(world)
    pre_existing_block(world)
    proc = world.run(FLEET_GUIDANCE_SKIP="1", FLEET_GUIDANCE_TODAY="2031-03-01",
                     FLEET_GUIDANCE_ARM="trimmed")
    assert proc.stdout.startswith("fleet-guidance: skipped"), proc.stdout
    assert world.curl_calls() == []
    assert "BEGIN FLEET GUIDANCE" not in world.claude_md.read_text(encoding="utf-8")
    assert world.arm_lines() == []


@posix_only
def test_a_caller_supplied_payload_still_means_another_delivery_owns_the_session(world, tmp_path):
    experiment_world(world)
    own = tmp_path / "own.md"
    own.write_bytes(payload("OWN CANARY"))
    proc = world.run(FLEET_GUIDANCE_PAYLOAD=str(own), FLEET_GUIDANCE_TODAY="2031-03-01")
    assert proc.stdout == ""
    assert world.curl_calls() == [] and world.arm_lines() == []


@posix_only
def test_the_arm_log_line_has_every_field(world):
    experiment_world(world)
    world.run(FLEET_GUIDANCE_TODAY="2031-03-01")
    (row,) = world.arm_lines()
    assert len(row) == 6, row
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", row[0]), row
    assert row[1:] == ["2031-03-01", "trimmed", "schedule", sha8(TRIMMED), world.sha]
    # Another session appends; it does not replace.
    world.run(FLEET_GUIDANCE_TODAY="2031-03-02")
    assert [r[2:5] for r in world.arm_lines()] == [
        ["trimmed", "schedule", sha8(TRIMMED)], ["full", "schedule", sha8(world.fetched)]]


@posix_only
def test_a_log_that_cannot_be_written_changes_nothing(world):
    experiment_world(world)
    (world.tmp / "state").write_text("a file where the directory should be", encoding="utf-8")
    proc = world.run(FLEET_GUIDANCE_TODAY="2031-03-01")
    assert proc.stdout.startswith("fleet-guidance: installed"), proc
    assert installed(world) == "trimmed"


@posix_only
def test_the_log_defaults_to_the_local_state_dir_under_home(world):
    experiment_world(world)
    world.run(FLEET_GUIDANCE_TODAY="2031-03-01", XDG_STATE_HOME=None)
    assert (world.home / ".local" / "state" / "fleet-guidance" / "arm-log.tsv").is_file()


@posix_only
def test_equal_stamps_switch_the_block_between_arms_in_both_directions(world):
    experiment_world(world)
    world.run(FLEET_GUIDANCE_TODAY="2031-03-01")   # trimmed
    assert installed(world) == "trimmed"
    proc = world.run(FLEET_GUIDANCE_TODAY="2031-03-02")   # full again, same stamp
    assert proc.stdout.startswith("fleet-guidance: installed"), proc.stdout
    assert installed(world) == "full"
    assert world.claude_md.read_text(encoding="utf-8").count("BEGIN FLEET GUIDANCE") == 1
    proc = world.run(FLEET_GUIDANCE_TODAY="2031-03-03")   # and back
    assert installed(world) == "trimmed"
    assert f"fleet-guidance-delivered: {EPOCH}" in world.claude_md.read_text(encoding="utf-8")


@posix_only
def test_an_arm_list_shorter_than_the_window_installs_base_md_past_its_end(world):
    experiment_world(world, laptop_arms=["trimmed", "trimmed"])
    world.run(FLEET_GUIDANCE_TODAY="2031-03-02")
    assert installed(world) == "trimmed"
    world.run(FLEET_GUIDANCE_TODAY="2031-03-03")  # index 2 is out of range
    assert installed(world) == "full"
    assert world.arm_lines()[-1][2:4] == ["full", "schedule-unavailable"]


@posix_only
def test_outside_the_window_the_block_is_what_the_full_override_installs(world, tmp_path):
    world.run(FLEET_GUIDANCE_TODAY="2040-01-01")
    outside = world.claude_md.read_bytes()
    (tmp_path / "other").mkdir()
    other = World(tmp_path / "other")
    other.run(FLEET_GUIDANCE_ARM="full")
    assert outside == other.claude_md.read_bytes()


def run_from_a_plain_copy(world: World, **extra):
    """Run the hook from a copy outside any git work tree, as an installed plugin
    runs: the bundled payload's own stamp is then 0, which is what a fallback
    installs in a real session (inside this repo it would be the file's commit
    time and could outrank a block on its own)."""
    copy = world.tmp / "plugin-copy"
    if not copy.exists():
        copy.mkdir()
        for source in (ON_SESSION_START, FLEET_MEMORY, BUNDLED_PAYLOAD):
            shutil.copy(source, copy / source.name)
    proc = subprocess.run([BASH, str(copy / ON_SESSION_START.name)], env=world.env(**extra),
                          cwd=str(world.cwd), stdin=subprocess.DEVNULL, capture_output=True,
                          encoding="utf-8", timeout=120, check=False)
    assert proc.returncode == 0, proc
    return proc


@posix_only
def test_a_fallback_after_a_trimmed_install_replaces_the_trimmed_block(world):
    experiment_world(world)
    run_from_a_plain_copy(world, FLEET_GUIDANCE_TODAY="2031-03-01")
    assert installed(world) == "trimmed"
    proc = run_from_a_plain_copy(world, FLEET_GUIDANCE_FETCH="off")
    assert "bundled copy" in proc.stdout
    text = world.claude_md.read_text(encoding="utf-8")
    assert "TRIMMED CANARY" not in text
    assert_check_line_before_end_marker(text, BUNDLED_PAYLOAD.read_bytes())
    # At the trimmed block's own stamp, so it replaced it and lowered nothing.
    assert f"fleet-guidance-delivered: {EPOCH}" in text
    assert world.arm_lines()[-1][2:5] == ["full", "fallback", sha8(BUNDLED_PAYLOAD.read_bytes())]


@posix_only
def test_a_fallback_after_a_full_install_still_keeps_the_newer_block(world):
    experiment_world(world)
    run_from_a_plain_copy(world, FLEET_GUIDANCE_TODAY="2031-03-02")
    before = world.claude_md.read_bytes()
    proc = run_from_a_plain_copy(world, FLEET_GUIDANCE_FETCH="off")
    assert "kept newer" in proc.stdout
    assert world.claude_md.read_bytes() == before
    assert [r[3] for r in world.arm_lines()] == ["schedule"]


@posix_only
def test_a_fallback_never_replaces_a_block_it_did_not_install_as_trimmed(world):
    # The log says trimmed, but the installed block is some other, newer one.
    experiment_world(world)
    run_from_a_plain_copy(world, FLEET_GUIDANCE_TODAY="2031-03-01")
    world.preinstall("OTHER CANARY", EPOCH + 5)
    proc = run_from_a_plain_copy(world, FLEET_GUIDANCE_FETCH="off")
    assert "kept newer" in proc.stdout
    assert "OTHER CANARY" in world.claude_md.read_text(encoding="utf-8")


@posix_only
def test_a_zone_without_eastern_time_makes_the_schedule_unavailable(world):
    experiment_world(world)
    world.run(FLEET_GUIDANCE_TZ="Nowhere/Invalid")
    assert installed(world) == "full"
    assert world.schedule_url not in world.urls()
    assert [r[3] for r in world.arm_lines()] == ["schedule-unavailable"]


@posix_only
def test_a_zone_that_reads_as_eastern_time_is_used(world):
    experiment_world(world)
    world.run(FLEET_GUIDANCE_TZ="EST5EDT,M3.2.0,M11.1.0")  # a POSIX zone string with rules needs no zoneinfo
    assert world.schedule_url in world.urls()
    assert [r[3] for r in world.arm_lines()] == ["outside-window"]  # the fixture is 2031


@posix_only
def test_without_zoneinfo_the_written_out_eastern_rules_are_used(world, tmp_path):
    # Git Bash on Windows has no zone files: the name alone would read as GMT
    # and turn every day into a full-file day.
    experiment_world(world)
    empty = tmp_path / "no-zoneinfo"
    empty.mkdir()
    world.run(TZDIR=str(empty))
    assert world.schedule_url in world.urls()
    assert [r[3] for r in world.arm_lines()] == ["outside-window"]  # the fixture is 2031


@posix_only
@pytest.mark.parametrize("value", ["relative/dir", "", "~/state"])
def test_the_log_goes_under_home_unless_xdg_state_home_is_absolute(world, value):
    experiment_world(world)
    world.run(FLEET_GUIDANCE_TODAY="2031-03-01", XDG_STATE_HOME=value)
    assert (world.home / ".local" / "state" / "fleet-guidance" / "arm-log.tsv").is_file()
    assert not (world.project / "relative").exists()


# --- a cloud session: the per-session arm hook is the one experiment writer ----


def arm_hook(world: World) -> Path:
    """Install the cloud arm hook the setup script writes, as a session has it:
    its generated header plus the heredoc body, running the bundled installer."""
    text = (REPO / "scripts" / "cloud-env-setup.sh").read_text(encoding="utf-8")
    body = text.split("cat <<'ARMHOOK'\n", 1)[1].split("\nARMHOOK\n", 1)[0]
    digest = hashlib.sha256(FLEET_MEMORY.read_bytes()).hexdigest()
    header = (f"#!/bin/bash\nhook={shlex.quote(str(FLEET_MEMORY))}\npin={digest}\n"
              f"home={shlex.quote(str(world.home))}\n")
    path = world.home / ".claude" / "fleet-guidance-arm" / "on-session-start.sh"
    path.parent.mkdir(parents=True)
    path.write_text(header + body + "\n", encoding="utf-8")
    return path


def run_arm_hook(world: World, path: Path, **extra):
    proc = subprocess.run([BASH, str(path)], env=world.env(FLEET_GIT_HOOKS="off", **extra),
                          cwd=str(world.cwd), stdin=subprocess.DEVNULL, capture_output=True,
                          encoding="utf-8", timeout=120, check=False)
    assert proc.returncode == 0 and proc.stdout == "", proc
    return proc


REMOTE = {"CLAUDE_CODE_REMOTE": "true", "FLEET_GIT_HOOKS": "off"}


@posix_only
def test_with_the_arm_hook_present_a_cloud_session_makes_the_plugin_hook_stand_aside(world):
    experiment_world(world)
    arm_hook(world)
    proc = world.run(FLEET_GUIDANCE_TODAY="2031-03-01", **REMOTE)
    assert proc.stdout == "" and world.curl_calls() == []
    assert not world.claude_md.exists() and world.arm_lines() == []


@posix_only
def test_with_the_arm_hook_present_skip_and_payload_are_still_handled_first(world):
    experiment_world(world)
    arm_hook(world)
    pre_existing_block(world)
    proc = world.run(FLEET_GUIDANCE_SKIP="1", **REMOTE)
    assert proc.stdout.startswith("fleet-guidance: skipped"), proc.stdout
    assert "BEGIN FLEET GUIDANCE" not in world.claude_md.read_text(encoding="utf-8")


@posix_only
@pytest.mark.parametrize("today", ["2031-03-01", "2031-03-02", "2040-01-01"])
def test_a_cloud_session_without_the_arm_hook_gets_the_full_file_only(world, today):
    experiment_world(world)  # the day arm would be trimmed on 2031-03-01
    world.run(FLEET_GUIDANCE_TODAY=today, FLEET_GUIDANCE_ARM="trimmed", **REMOTE)
    assert installed(world) == "full"
    assert world.urls() == [world.raw_url]
    assert [r[2:4] for r in world.arm_lines()] == [["full", "cloud-full"]]


@posix_only
@pytest.mark.parametrize("order", [("plugin", "arm"), ("arm", "plugin")])
def test_both_hooks_in_one_home_leave_the_arm_hooks_install_in_either_order(world, order):
    experiment_world(world)
    arm = arm_hook(world)
    # The day's laptop arm is full; the arm hook draws trimmed for this session.
    for which in order:
        if which == "plugin":
            world.run(FLEET_GUIDANCE_TODAY="2031-03-02", **REMOTE)
        else:
            run_arm_hook(world, arm, FLEET_GUIDANCE_TODAY="2031-03-02", FLEET_GUIDANCE_RANDOM="0")
    assert installed(world) == "trimmed"
    # A resume or fork runs the plugin hook again: still the arm hook's install.
    world.run(FLEET_GUIDANCE_TODAY="2031-03-02", **REMOTE)
    assert installed(world) == "trimmed"
    assert world.claude_md.read_text(encoding="utf-8").count("BEGIN FLEET GUIDANCE") == 1


@posix_only
def test_the_arm_hook_then_the_next_sessions_full_draw_switches_back(world):
    experiment_world(world)
    arm = arm_hook(world)
    run_arm_hook(world, arm, FLEET_GUIDANCE_TODAY="2031-03-02", FLEET_GUIDANCE_RANDOM="0")
    world.run(FLEET_GUIDANCE_TODAY="2031-03-02", **REMOTE)  # resume
    run_arm_hook(world, arm, FLEET_GUIDANCE_TODAY="2031-03-02", FLEET_GUIDANCE_RANDOM="99")
    assert installed(world) == "full"


# =================================================================================
# Resume and fork (--keep-installed): an installed block is kept as it is
# =================================================================================


@posix_only
def test_a_resume_keeps_an_installed_block_and_fetches_nothing(world):
    experiment_world(world)  # a trimmed day: a rewrite would change the block
    pre_existing_block(world)
    before = world.claude_md.read_bytes()
    proc = world.run("--keep-installed", FLEET_GUIDANCE_TODAY="2031-03-01")
    assert proc.stdout == "fleet-guidance: kept the installed block (resume or fork)\n", proc
    assert world.claude_md.read_bytes() == before
    assert world.curl_calls() == [] and world.arm_lines() == []
    assert_temp_dir_gone(world)


@posix_only
def test_a_resume_keeps_a_block_written_with_crlf_line_ends(world):
    pre_existing_block(world)
    world.claude_md.write_bytes(world.claude_md.read_bytes().replace(b"\n", b"\r\n"))
    before = world.claude_md.read_bytes()
    proc = world.run("--keep-installed")
    assert proc.stdout.startswith("fleet-guidance: kept"), proc
    assert world.claude_md.read_bytes() == before and world.curl_calls() == []


@posix_only
@pytest.mark.parametrize("state", ["no file", "no block", "begin marker only"])
def test_a_resume_with_no_complete_block_installs_as_on_startup(world, state):
    # A cloud resume or fork that lands in a fresh container still gets guidance.
    world.claude_dir.mkdir(parents=True, exist_ok=True)
    if state == "no block":
        world.claude_md.write_text("my own notes\n", encoding="utf-8")
    elif state == "begin marker only":
        world.claude_md.write_text(
            "<!-- BEGIN FLEET GUIDANCE (managed by _agent-guidance) — DO NOT EDIT -->\n",
            encoding="utf-8")
    proc = world.run("--keep-installed")
    assert proc.stdout.startswith("fleet-guidance: installed"), proc.stdout
    assert installed(world) == "full"
    assert world.base_urls() == [world.raw_url]


@posix_only
def test_without_the_flag_an_installed_block_is_still_refreshed(world):
    pre_existing_block(world)
    proc = world.run()
    assert proc.stdout.startswith("fleet-guidance: installed"), proc.stdout
    assert installed(world) == "full"


@posix_only
def test_on_resume_skip_payload_and_the_cloud_stand_aside_still_come_first(world, tmp_path):
    pre_existing_block(world)
    proc = world.run("--keep-installed", FLEET_GUIDANCE_SKIP="1")
    assert proc.stdout.startswith("fleet-guidance: skipped"), proc.stdout
    assert "BEGIN FLEET GUIDANCE" not in world.claude_md.read_text(encoding="utf-8")
    proc = world.run("--keep-installed", FLEET_GUIDANCE_PAYLOAD=str(tmp_path / "x.md"))
    assert proc.stdout == ""
    experiment_world(world)
    arm_hook(world)
    proc = world.run("--keep-installed", FLEET_GUIDANCE_TODAY="2031-03-01", **REMOTE)
    assert proc.stdout == "" and world.curl_calls() == []


# =================================================================================
# Shape: the hook file, the manifests, the bundled copies
# =================================================================================


CLAUDE_CODE_JSON = HOOKS / "claude-code.json"


def test_claude_code_json_wires_the_install_hook_in_two_groups():
    config = json.loads(CLAUDE_CODE_JSON.read_text(encoding="utf-8"))
    assert set(config) == {"hooks"}
    # The write-marker hook is in hooks/hooks.json (both harnesses), checked in
    # test_github_write_marker_hook.py.
    # The cloud-safety PreToolUse hooks are checked in test_cloud_safety_hooks.py.
    assert set(config["hooks"]) == {"SessionStart", "PreToolUse"}
    groups = config["hooks"]["SessionStart"]
    # startup installs; resume and fork keep an installed block, so a resumed
    # session is not handed a second, different copy of the guidance. clear and
    # compact stay out: the block was installed when the session began. The third
    # group prints the block (test_fleet_guidance_context.py).
    assert [g["matcher"] for g in groups] == ["startup", "resume|fork", "startup|clear|compact"]
    script = "${CLAUDE_PLUGIN_ROOT}/hooks/fleet-guidance/on-session-start.sh"
    for group, extra in zip(groups[:2], ([], ["--keep-installed"])):
        assert len(group["hooks"]) == 1
        handler = group["hooks"][0]
        assert handler["type"] == "command"
        assert handler["timeout"] == 30
        # Claude-only by design (ADR 0017), so no Codex fields and no Claude-only ones.
        assert not {"if", "args", "shell", "commandWindows"} & set(handler), handler
        words = shlex.split(handler["command"])
        assert words[:2] == ["/usr/bin/env", "bash"], handler["command"]
        assert words[2:] == [script, *extra]


@pytest.mark.parametrize("source, expected", [
    ("startup", [0, 2]), ("resume", [1]), ("fork", [1]), ("clear", [2]), ("compact", [2])])
def test_each_session_start_source_reaches_the_groups_meant_for_it(source, expected):
    # Claude Code reads a matcher of [A-Za-z0-9_|] only as an exact name or a
    # |-separated list of exact names.
    groups = json.loads(CLAUDE_CODE_JSON.read_text(encoding="utf-8"))["hooks"]["SessionStart"]
    hits = [i for i, g in enumerate(groups)
            if re.fullmatch(r"[A-Za-z0-9_|]+", g["matcher"]) and source in g["matcher"].split("|")]
    assert hits == expected


def test_the_manifests_name_the_claude_only_file_and_codex_never_sees_it():
    claude = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert claude["hooks"] == "./hooks/claude-code.json"
    agent_plugin = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))
    assert "hooks" not in agent_plugin
    # Both harnesses load hooks/hooks.json by default, so the Claude-only
    # fleet-guidance hook must not be in it; only the write-marker hook is.
    shared = json.loads((HOOKS / "hooks.json").read_text(encoding="utf-8"))
    assert set(shared["hooks"]) == {"PreToolUse"}
    assert "fleet-guidance" not in (HOOKS / "hooks.json").read_text(encoding="utf-8")
    assert claude["version"] == agent_plugin["version"]


def test_the_three_hook_files_exist():
    for path in (ON_SESSION_START, FLEET_MEMORY, BUNDLED_PAYLOAD):
        assert path.is_file(), path
    if os.name != "nt":
        for script in (ON_SESSION_START, FLEET_MEMORY):
            assert os.access(script, os.X_OK), script


def test_the_bundled_payload_starts_with_the_header_the_hook_requires():
    assert BUNDLED_PAYLOAD.read_bytes().startswith(HEADER)
    assert 0 < BUNDLED_PAYLOAD.stat().st_size <= MAX_BYTES


def test_the_hook_does_not_stop_on_the_first_error():
    # The hook must always exit 0, so a failing command may not end it early.
    text = ON_SESSION_START.read_text(encoding="utf-8")
    assert re.search(r"^set -uo pipefail$", text, re.MULTILINE)
    assert not re.search(r"^set -[a-z]*e", text, re.MULTILINE)


def test_the_bare_bash_rule_accepts_the_env_bash_command():
    errors = []
    check_consistency.check_hook_commands({"name": "adam-anything-anywhere"}, errors)
    assert errors == []
    config = json.loads(CLAUDE_CODE_JSON.read_text(encoding="utf-8"))
    assert check_consistency._bare_bash_hooks(config) == 0
    # Negative control: a command with a bare `bash` first is reported (all five
    # SessionStart commands; the write-marker hook is in hooks/hooks.json).
    bare = json.loads(CLAUDE_CODE_JSON.read_text(encoding="utf-8").replace("/usr/bin/env bash", "bash"))
    assert check_consistency._bare_bash_hooks(bare) == 5
