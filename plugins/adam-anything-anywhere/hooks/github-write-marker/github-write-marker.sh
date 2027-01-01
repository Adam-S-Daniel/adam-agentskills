#!/usr/bin/env bash
# github-write-marker.sh — an agent's GitHub write carries the agent marker.
#
# THE CONTRACT
# ------------
# Every write an agent makes on GitHub goes out as Adam's own account. So
# every PR or issue body, issue or PR comment, review body and review reply an
# agent writes ends with the footer
#
#   <sub>🤖 Written by <agent> on behalf of @Adam-S-Daniel</sub>
#
# and an agent never submits an APPROVE review: an approval cannot carry the
# marker and reads as Adam's own sign-off. This PreToolUse hook blocks the
# write that breaks either rule and tells the agent what to append, so the
# agent corrects it and retries. It never rewrites the body itself. See
# docs/decisions/0023-mark-agent-contributions.md and the "Agent-made GitHub
# contributions carry a marker" section of agents-md/base.md.
#
# WHAT IT CHECKS
# --------------
# The marker check is the LEXICAL token `on behalf of @Adam-S-Daniel`, which
# the fleet's AST rule permits for a lexical token. Deciding WHETHER a Bash
# command is a GitHub write is a question of shape, so that part tokenizes
# the command with Python's `shlex` instead of matching a regex over its text.
#
# - MCP tools, matched by a regex on the tool NAME, never by a remembered
#   connector prefix (the claude.ai connector's prefix varies by surface):
#     ^mcp__.*github.*__(add_issue_comment|issue_write|create_pull_request|
#       update_pull_request|pull_request_review_write|
#       add_comment_to_pending_review|add_reply_to_pull_request_comment|
#       update_issue_comment)$
#   in any letter case (`mcp__GitHub__...` too).
#   `event: APPROVE` (any case) is blocked. A non-empty `body` without the
#   token is blocked. No `body` at all (labels or state only) is allowed.
# - Bash, on `tool_input.command`. Heredoc bodies are cut out, then the rest
#   is split into words and control operators by
#   `shlex.shlex(posix=True, punctuation_chars=True)` with
#   `whitespace_split`. A word is in COMMAND POSITION at the start or after
#   `;`, `&&`, `||`, `|`, `&`, a newline or `(` (so an unquoted `$(...)`
#   counts), past any `NAME=value` prefixes and simple wrappers (`env`,
#   `command`, `exec`, `sudo`, `nohup`, `time`, `xargs`, `!`, `{`, `if`,
#   `then`, `do`, ...) and their dash options. `bash|sh|zsh|dash -c '<cmd>'`,
#   `eval`, a `$(...)` inside a word and a backtick span are checked as
#   commands of their own. A GitHub write is a command-position `gh` (or a
#   path ending in `/gh`) running `issue create|comment|edit`,
#   `pr create|comment|edit|review|merge`, `issue|pr close|reopen` (whose
#   body is `--comment`), or `api` with `-X`/`--method`
#   POST|PATCH|PUT or a `-f`/`-F body=` field, to a path containing
#   `/issues`, `/pulls` or `/comments`. `gh` text inside an argument
#   (`echo "gh issue comment ..."`, `grep "gh pr create" f`) is not a write.
#   The flags below are read from that command's own words.
#   `gh pr review --approve` (or `-a`) is blocked. Any other write is allowed
#   when the command text holds the token, or when a `--body-file`/`-F
#   <path>` or `body=@<path>` file exists and holds it; a write with no body
#   flag at all (`gh issue edit --add-label x`) is allowed; the rest is
#   blocked. A body-file path is expanded first: `$NAME`/`${NAME}` from
#   `NAME=value` assignments (standalone, `export`ed, or a prefix) earlier in
#   the same command, then from the hook's own environment, then `~`; a
#   relative one is resolved against the last `cd` before it in the command (a
#   `cd` inside `( )` ends with it), or the hook's `cwd` when no such file is
#   there; on Windows, Git
#   Bash's `/c/...` and `/tmp/...` are read as the drive and the temp folder.
#   A path that still holds `$`, cannot be read, or is `-` (stdin) is named in
#   the block message.
# - A body file is often written by the same command that posts it, so it does
#   not exist yet when this hook runs. A write the rules above would block is
#   therefore traced (TEXT WRITTEN BY THE SAME COMMAND below): it is accepted
#   when every step that made its body is one the hook fully understands,
#   always runs (no loop, `if`, `||`, group or background job), and
#   the text comes from a file holding the token, or from the body of the same
#   issue, PR or comment, fetched to be edited and sent back (an agent's own
#   was checked when it was posted; a person's has no marker and needs none).
#   So is an inline body of the form `--body "$(cat <file>)"`. Every write in
#   the command must trace, and the privacy denylist reads every file and text
#   an accepted body is made from. Any other step leaves the block in place.
#   If `shlex` cannot tokenize the command (an unbalanced quote), the hook
#   falls back to the old regex over the whole text, which errs toward
#   checking.
#
# THE PRIVACY DENYLIST
# ---------------------
# An issue or PR comment is public the moment it posts, and no CI job runs on
# it. So before the marker check, every GitHub write this hook can see is
# checked for personal details, and blocked when one is found:
#
# - the patterns in `PRIVACY_DENYLIST_FILE`, else `~/.config/privacy-denylist.txt`
#   (one Python regular expression per line, `#` comments and blank lines
#   skipped, matched case-insensitively: the format
#   `.githooks/privacy-denylist.py` reads);
# - this machine's account name inside a home-directory path, and its hostname
#   as a whole word, under the identity rules of agent-checks' `local-identity`
#   (`AGENT_CHECKS_LOCAL_USER`/`AGENT_CHECKS_LOCAL_HOST` override the lookup,
#   even when empty; generic names are not checked; nothing under
#   `GITHUB_ACTIONS=true`). One difference: the hostname is matched in any
#   case and a `-` or `_` next to it still ends the word, so a branch named
#   `<host>-fix` is caught.
#
# With no denylist file (any cloud session) only the identity names are
# checked, silently; a pattern that does not compile is skipped with a warning
# naming its number. The fields checked are the user-visible ones:
#
# - `gh issue|pr create|comment|edit|review|close|reopen|merge`: `--title`,
#   `--body`, `--body-file` contents, `--comment`, `--head`, `--subject`;
# - `gh api` with a write method (or a field and no method): every `-f`/`-F`
#   field value, a `key=@file` file's contents and an `--input` file's
#   contents; `-` (stdin) means the command's heredoc bodies;
# - `git push`: the destination of each refspec (`<sha>:refs/heads/<name>`,
#   `HEAD:<name>`), or the current branch for `git push`, `git push origin`
#   and `git push origin HEAD`;
# - a GitHub MCP tool that is not a read (`get_`/`list_`/`search_`/`*_read`):
#   every string in its input but `owner` and `repo`.
#
# A command `shlex` cannot tokenize is checked as a whole. The block names the
# field and the pattern NUMBER (or "this machine's hostname"), never the
# matched text or the pattern, so the hook's own output leaks nothing.
#
# KNOWN GAPS: a command that holds the token anywhere passes as a whole, so a
# chain of two writes with one marked passes too. Quote context is lost after
# tokenizing, so a single-quoted `'$(gh pr comment ...)'` or backtick span is
# still checked as a write, and a single-quoted `'$VAR'` path is expanded. A
# `cd` to a path the hook cannot expand is ignored, and a prefix assignment is
# applied to its own command's path although bash would not. A program in the
# command that reads a marked file, or whose own text holds the token, is
# trusted to keep the marker in the body it writes, and a file it opens by a
# name built at run time is not seen by the denylist. A `gh` reached through anything the wrapper list
# does not name (`ssh host gh ...`, `find -exec gh ...`, a function or alias)
# is not seen.
#
# EXIT CODES (Claude Code PreToolUse): 0 allows the call; 2 blocks it and
# shows stderr to the agent. Anything this hook cannot read is ALLOWED with a
# stderr warning: a broken hook must not wedge every tool call.
#
# The footer names the agent from `AGENT_NAME`: `codex` gives `Codex`, any
# other value gives `Claude Code`. With `AGENT_NAME` unset, a Codex run is
# told apart the way adam-agentskills' `hooks/lib/harness.sh` does it: a
# `transcript_path` under `/.codex/`, or `PLUGIN_ROOT` set without
# `CLAUDE_PROJECT_DIR`.
#
# CODEX loads the same script as a plugin hook (adam-agentskills#198). Its
# PreToolUse event names its shell tool `Bash` and puts the command in
# `tool_input.command`, and exit 2 with stderr blocks the call, as in Claude
# Code. In case a Codex version reports the shell differently, the shell
# names `exec_command`, `shell` and `local_shell` are read as `Bash` too, and
# a command given as a list of words is joined back into one line.
set -uo pipefail

# Read stdin ONCE.
EVENT="$(cat 2>/dev/null)" || EVENT=""

# Fast path: nothing GitHub-shaped (or push-shaped) in the event, nothing to
# check. Every Bash
# call reaches this hook when it is registered on `Bash`, so the common case
# never starts an interpreter.
case "$EVENT" in
    *gh*|*[Gg][Ii][Tt][Hh][Uu][Bb]*|*push*) ;;
    *) exit 0 ;;
esac

if ! command -v python3 >/dev/null 2>&1; then
    echo "github-write-marker: DEGRADED — python3 is not on PATH; GitHub writes are not being checked for the agent marker." >&2
    exit 0
fi

# The event travels in the environment because stdin carries the script.
rc=0
GITHUB_WRITE_MARKER_EVENT="$EVENT" python3 - <<'PY' || rc=$?
import fnmatch
import json
import os
import re
import shlex
import socket
import subprocess
import sys
import tempfile
import time

TOKEN = "on behalf of @Adam-S-Daniel"
AGENT = "Codex" if os.environ.get("AGENT_NAME", "").strip().lower() == "codex" else "Claude Code"
FOOTER = "<sub>🤖 Written by %s on behalf of @Adam-S-Daniel</sub>" % AGENT

MCP_TOOL = re.compile(
    r"^mcp__.*github.*__(add_issue_comment|issue_write|create_pull_request|"
    r"update_pull_request|pull_request_review_write|add_comment_to_pending_review|"
    r"add_reply_to_pull_request_comment|update_issue_comment)$", re.I)

# Any GitHub MCP tool, and the ones that only read (left out of the denylist).
MCP_GITHUB = re.compile(r"^mcp__.*github.*__(.+)$", re.I)
MCP_READ = re.compile(r"^(?:get_|list_|search_)|_read$", re.I)

# Bash, REGEX FALLBACK: used only when shlex cannot tokenize the command.
# A gh subcommand that writes a body-bearing object.
GH_WRITE = re.compile(r"\bgh\s+(?:issue\s+(?:create|comment|edit)|pr\s+(?:create|comment|edit|review))\b")
# Closing or reopening with a comment, or merging with a body.
GH_CLOSE = re.compile(
    r"\bgh\s+(?:(?:issue|pr)\s+(?:close|reopen)\b[^;&|\n]{0,4000}?\s(?:--comment|-c)"
    r"|pr\s+merge\b[^;&|\n]{0,4000}?\s(?:--body|--body-file|-b|-F))"
    r"(?=\s|=)(?![\s=]+(?:''|\"\")(?:\s|$))")
GH_PR_REVIEW = re.compile(r"\bgh\s+pr\s+review\b")
APPROVE_FLAG = re.compile(r"(?:^|\s)(?:--approve|-a)(?=\s|=|$|[;&|)])")
# Bash, regex fallback for the denylist: anything that may write to GitHub.
GH_ANY_WRITE = re.compile(
    r"\bgh\s+(?:issue|pr|api|release|gist|repo|label)\b|\bgit\b.*\bpush\b")
# Bash: `gh api` writing to an issues, pulls or comments endpoint.
GH_API = re.compile(r"\bgh\s+api\b")
API_METHOD = re.compile(r"(?:^|\s)(?:-X|--method)(?:\s+|=)?['\"]?(?:POST|PATCH|PUT)\b", re.I)
API_BODY_FIELD = re.compile(r"(?:^|\s)(?:-f|-F|--field|--raw-field)(?:\s+|=)['\"]?body=")
API_PATH = re.compile(r"/(?:issues|pulls|comments)\b")
# Does the command carry a body at all?
BODY_FLAG = re.compile(r"(?:^|\s)(?:--body|--body-file|-b|-F)(?=\s|=)")
# Files that may carry the body.
BODY_FILE = re.compile(r"(?:^|\s)(?:--body-file|-F)(?:\s+|=)(['\"]?)([^\s'\"]+)\1")
API_BODY_FILE = re.compile(r"(?:^|\s)(?:-F|--field)(?:\s+|=)['\"]?body=@([^\s'\"]+)")

# Bash, TOKENIZED: the characters shlex splits out as operators. A newline is
# one too, so it separates commands the way `;` does.
PUNCT = "();<>|&\n"
ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
VAR_REF = re.compile(r"\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))")
# `<<WORD`, `<<-WORD`, `<<'WORD'`, `<<"WORD"`, `<<\WORD` (not `<<<`).
HEREDOC_OP = re.compile(
    r"<<(-?)[ \t]*(?:'([^'\n]*)'|\"([^\"\n]*)\"|\\?([^\s;&|()<>'\"]+))")
# Words that run the command after them; their dash options are skipped.
WRAPPERS = {"env", "command", "exec", "sudo", "nohup", "time", "nice", "xargs",
            "!", "{", "if", "then", "else", "elif", "do", "while", "until"}
SHELLS = {"bash", "sh", "zsh", "dash"}
WRITE_METHODS = {"POST", "PATCH", "PUT"}


def allow():
    sys.exit(0)


def block(what):
    sys.stderr.write(
        "github-write-marker: blocked — %s goes out as @Adam-S-Daniel with no "
        "agent marker. End the body with this line, on its own, then retry:\n"
        "%s\n"
        "(ADR 0023: docs/decisions/0023-mark-agent-contributions.md in "
        "Adam-S-Daniel/_agent-guidance.)\n" % (what, FOOTER))
    sys.exit(2)


def block_approve():
    sys.stderr.write(
        "github-write-marker: blocked — an agent never submits an APPROVE review "
        "on Adam's account: an approval cannot carry the agent marker and reads "
        "as his own sign-off. Submit a COMMENT review instead, its body ending "
        "with this line, and leave the approval to Adam:\n%s\n" % FOOTER)
    sys.exit(2)


def block_unreadable(unreadable):
    lines = "".join("  %s — %s\n" % pr for pr in unreadable)
    sys.stderr.write(
        "github-write-marker: blocked — this GitHub write takes its body from a "
        "file the hook could not read, so it cannot see whether the body "
        "carries the agent marker:\n%s"
        "Pass a literal path to a file that exists (write it in an earlier "
        "command), or put the marker in the command text itself, then retry. The body must end with this line, "
        "on its own:\n%s\n"
        "(ADR 0023: docs/decisions/0023-mark-agent-contributions.md in "
        "Adam-S-Daniel/_agent-guidance.)\n" % (lines, FOOTER))
    sys.exit(2)


def block_denylist(field, what):
    sys.stderr.write(
        "github-write-marker: blocked — the %s of this GitHub write matches %s. "
        "GitHub text is public the moment it posts, and an edit keeps the old "
        "text in its history. Reword it without that detail, then retry. The "
        "matched text is not shown here on purpose.\n" % (field, what))
    sys.exit(2)


# ── Privacy denylist ───────────────────────────────────────────────────────
GENERIC_USERS = {"root", "runner", "user", "ubuntu", "agent", "codex", "node",
                 "vscode", "dev", "admin", "administrator", "codespace",
                 "gitpod", "git", "nobody"}
# Hostnames that are ordinary words or stock image names (agent-checks'
# local_generic_hosts), so a body saying "ubuntu-latest" or "the build" on a
# machine named that way is not a leak.
GENERIC_HOSTS = {"ubuntu", "debian", "fedora", "centos", "alpine", "arch",
                 "raspberrypi", "build", "main", "master", "dev", "devbox",
                 "server", "desktop", "laptop", "workstation", "runner", "home",
                 "test"}


def denylist_patterns():
    """[(number, compiled)] from the denylist file; [] when there is none."""
    path = os.environ.get("PRIVACY_DENYLIST_FILE") or os.path.join(
        os.path.expanduser("~"), ".config", "privacy-denylist.txt")
    try:
        with open(path, encoding="utf-8") as fh:
            raw = fh.read()
    except FileNotFoundError:
        return []
    except Exception as exc:
        sys.stderr.write("github-write-marker: WARNING — the privacy denylist "
                         "could not be read (%s); checking identity names only."
                         "\n" % exc.__class__.__name__)
        return []
    entries = [ln.strip() for ln in raw.replace("\r\n", "\n").split("\n")]
    entries = [e for e in entries if e and not e.startswith("#")]
    out = []
    for number, pattern in enumerate(entries, start=1):
        try:
            out.append((number, re.compile(pattern, re.I)))
        except re.error:
            sys.stderr.write("github-write-marker: WARNING — privacy denylist "
                             "pattern #%d is not a valid regular expression; "
                             "it is skipped.\n" % number)
    return out


def identity_patterns():
    """[(description, compiled)] for this machine's account and host names,
    under agent-checks' local-identity rules."""
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return []
    if "AGENT_CHECKS_LOCAL_USER" in os.environ:
        user = os.environ["AGENT_CHECKS_LOCAL_USER"]
    else:
        try:
            import pwd
            user = pwd.getpwuid(os.getuid()).pw_name
        except Exception:
            user = ""
    if "AGENT_CHECKS_LOCAL_HOST" in os.environ:
        host = os.environ["AGENT_CHECKS_LOCAL_HOST"]
    else:
        try:
            host = socket.gethostname().split(".")[0]
        except Exception:
            host = ""
    out = []
    if "\n" not in user and len(user) >= 3 and user.lower() not in GENERIC_USERS:
        u = re.escape(user)
        out.append(("this machine's account name in a home-directory path",
                    re.compile(r"(/home/|/Users/|\\{1,2}(home|Users)\\{1,2})%s"
                               r"([^A-Za-z0-9_-]|$)|-home-%s-" % (u, u))))
    lower = host.lower()
    if ("\n" not in host and len(host) >= 4 and lower != "localhost"
            and lower not in GENERIC_HOSTS
            and not (re.fullmatch(r"[0-9a-f]+", lower) and len(host) >= 12)):
        out.append(("this machine's hostname",
                    re.compile(r"(^|[^A-Za-z0-9])%s([^A-Za-z0-9]|$)"
                               % re.escape(host), re.I)))
    return out


def check_denylist(fields, identity=True):
    """Block on the first (field, text) holding a denylisted detail."""
    if not fields:
        return
    checks = [("privacy denylist pattern #%d" % n, rx)
              for n, rx in denylist_patterns()]
    if identity:
        checks += identity_patterns()
    for field, text in fields:
        if not isinstance(text, str) or not text:
            continue
        for what, rx in checks:
            if rx.search(text):
                block_denylist(field, what)


def read_text(path, cwd):
    if cwd and not os.path.isabs(path):
        path = os.path.join(cwd, path)
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except Exception:
        return None  # the marker check reports a body file it cannot read


def current_branch(cwd):
    try:
        out = subprocess.run(["git", "symbolic-ref", "--short", "-q", "HEAD"],
                             cwd=cwd or None, capture_output=True, text=True,
                             timeout=3)
        return out.stdout.strip() if out.returncode == 0 else ""
    except Exception:
        return ""


# ── Bash: deciding what is a GitHub write ──────────────────────────────────
# Each write found is a record: {"marker": bool (the marker rule applies),
# "approve": bool, "has_body": bool, "paths": [body-file paths, expanded],
# "fields": [(name, text)], "files": [(name, path)], "stdin": bool,
# "branch": bool (a push of the current branch), "cwd": str or None,
# "values": [inline body texts], "shell": the Shell at that point or None,
# "at": how many trace entries came before it, "edits": the item whose body it
# replaces, as `item_of` names it, or None}.

def record(**kw):
    rec = {"marker": True, "approve": False, "has_body": False, "paths": [],
           "fields": [], "files": [], "stdin": False, "branch": False,
           "cwd": None, "values": [], "shell": None, "at": 0,
           "edits": None}
    rec.update(kw)
    return rec


def expand(text, shell_vars):
    """$NAME/${NAME} from inline assignments, then the environment, then ~."""
    text = VAR_REF.sub(
        lambda m: shell_vars.get(m.group(1) or m.group(2), m.group(0)), text)
    return os.path.expanduser(os.path.expandvars(text))


def native(path):
    """Git Bash's `/c/x` and `/tmp/x` as paths Windows Python can open."""
    if os.name != "nt":
        return path
    m = re.match(r"^/([A-Za-z])(/.*)?$", path)
    if m:
        return "%s:%s" % (m.group(1), m.group(2) or "/")
    if path == "/tmp" or path.startswith("/tmp/"):
        return tempfile.gettempdir() + path[4:]
    return path


NETWORK = re.compile(r"^(?://|\\\\)")


class Trace(list):
    """The pipelines so far (TEXT WRITTEN BY THE SAME COMMAND below)."""

    def __init__(self, entries=(), sure=True):
        super().__init__(entries)
        self.answers = {}
        self.sure = sure  # every command of it runs, in order


class Shell:
    """What the walk over one command knows so far."""

    def __init__(self, cwd, shell_vars=None, trace=None):
        self.cwd = self.start = self.last = cwd
        self.vars = {} if shell_vars is None else shell_vars
        self.trace = Trace() if trace is None else trace
        self.pipe = None  # the pipeline being read, not in the trace yet

    def child(self):
        """A subshell: its `cd` and assignments do not reach this one."""
        sh = Shell(self.cwd, dict(self.vars), self.trace)
        sh.start, sh.last = self.start, self.last
        return sh

    def path(self, word):
        """A word as a path; one still holding `$`, or `-`, is left alone."""
        word = native(expand(word, self.vars))
        if word == "-" or "$" in word:
            return word
        if not word:
            return word
        # As the kernel reads it: `..` after a symbolic link leaves its target.
        real = os.path.normpath if NETWORK.match(word) else os.path.realpath
        try:
            path = real(os.path.join(self.cwd, word))
        except (OSError, ValueError):
            return word
        if self.cwd != self.start and not os.path.isabs(word):
            # A `cd` that failed, or was undone in a way not followed here.
            first = real(os.path.join(self.start, word))
            if not os.path.exists(path) and os.path.exists(first):
                return first
        return path


def regex_records(text):
    """The pre-tokenizer check over raw text; it errs toward checking."""
    is_close = bool(GH_CLOSE.search(text))
    is_gh_write = is_close or bool(GH_WRITE.search(text))
    is_api_write = bool(GH_API.search(text) and API_PATH.search(text)
                        and (API_METHOD.search(text) or API_BODY_FIELD.search(text)))
    # The denylist reads the whole command when it cannot be tokenized.
    whole = record(marker=False, fields=[("command", text)])
    if not (is_gh_write or is_api_write):
        return [whole] if GH_ANY_WRITE.search(text) else []
    return [whole, record(
        approve=bool(GH_PR_REVIEW.search(text) and APPROVE_FLAG.search(text)),
        has_body=bool(is_close or (is_gh_write and BODY_FLAG.search(text))
                      or (is_api_write and API_BODY_FIELD.search(text))),
        paths=[expand(p, {}) for _, p in BODY_FILE.findall(text)]
              + [expand(p, {}) for p in API_BODY_FILE.findall(text)],
    )]


def strip_heredocs(text, bodies=None):
    """Drop heredoc bodies (and backslash-newlines) outside quotes, so body
    prose is never tokenized as shell. Returns None when a heredoc has no
    closing delimiter line; the caller then tokenizes the text as it is.
    Each body dropped is appended to `bodies` when one is given, as (text,
    whether its delimiter was quoted, so the shell expands nothing in it)."""
    out, pending, quote = [], [], None
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if quote == "'":
            out.append(c)
            if c == "'":
                quote = None
            i += 1
            continue
        if c == "\\" and i + 1 < n:
            if text[i + 1] != "\n":
                out.append(text[i:i + 2])
            i += 2
            continue
        if quote == '"':
            out.append(c)
            if c == '"':
                quote = None
            i += 1
            continue
        if c in "'\"":
            quote = c
            out.append(c)
            i += 1
            continue
        if text.startswith("<<", i) and not text.startswith("<<<", i):
            m = HEREDOC_OP.match(text, i)
            if m:
                delim = next(g for g in m.group(2, 3, 4) if g is not None)
                quoted = m.group(4) is None or "\\" in m.group(0)
                pending.append((delim, m.group(1) == "-", quoted))
                out.append(text[i:m.end()])
                i = m.end()
                continue
        if c == "\n" and pending:
            out.append(c)
            j = i + 1
            for delim, strip_tabs, quoted in pending:
                body = []
                while True:
                    k = text.find("\n", j)
                    line = text[j:] if k == -1 else text[j:k]
                    if (line.lstrip("\t") if strip_tabs else line) == delim:
                        j = n if k == -1 else k + 1
                        break
                    if k == -1:
                        return None
                    body.append(line)
                    j = k + 1
                if bodies is not None:
                    bodies.append(("\n".join(body), quoted))
            pending = []
            i = j
            continue
        out.append(c)
        i += 1
    return "".join(out)


def tokenize(text):
    lex = shlex.shlex(text, posix=True, punctuation_chars=PUNCT)
    lex.whitespace_split = True
    lex.whitespace = " \t\r"
    lex.commenters = ""
    return list(lex)


def is_op(tok):
    return tok != "" and all(ch in PUNCT for ch in tok)


def is_redirect(tok):
    # `>`, `>>`, `2>&1`'s `>&`, `<<`, `&>`; but `<(` and `>(` open a command.
    return (is_op(tok) and (tok[0] in "<>" or tok.startswith("&>"))
            and not tok.endswith("("))


def split_commands(tokens, heredocs=()):
    """The command as steps: ("cmd", words, redirections, heredoc texts) for
    each simple command and ("op", token) for each operator between them."""
    heredocs = list(heredocs)
    steps, words, redirs, texts, op = [], [], [], [], None

    def close():
        if words or redirs:
            steps.append(("cmd", list(words), list(redirs), list(texts)))
        del words[:], redirs[:], texts[:]

    for t in tokens:
        if op is not None:
            if op == "<<":
                if heredocs:
                    texts.append(heredocs.pop(0)[0])
            else:
                redirs.append((op, t))
            op = None
        elif is_op(t) and is_redirect(t):
            op = t
            if t[0] == ">" and words and words[-1] in ("1", "2"):
                if words.pop() == "2":
                    op = "2" + t  # `2>` carries no text of the command's
        elif is_op(t):
            close()
            steps.append(("op", t))
        else:
            words.append(t)
    close()
    return steps


def substitutions(word, first=False):
    """The text of each `$(...)` inside one word (a quoted one stays one), or
    of the first only."""
    found, start = [], 0
    while True:
        i = word.find("$(", start)
        if i == -1 or (first and found):
            return found
        depth, j = 1, i + 2
        while j < len(word) and depth:
            depth += {"(": 1, ")": -1}.get(word[j], 0)
            j += 1
        found.append(word[i + 2:j - 1] if depth == 0 else word[i + 2:])
        start = i + 2


GH_TEXT_FLAGS = {"--title": "title", "-t": "title", "--body": "body",
                 "-b": "body", "--comment": "comment", "-c": "comment",
                 "--head": "head", "-H": "head", "--subject": "subject",
                 "-s": "subject"}
GH_DENYLIST_ACTS = {"create", "comment", "edit", "review", "close", "reopen",
                    "merge"}
API_VALUE_FLAGS = {"-H", "--header", "-q", "--jq", "-t", "--template",
                   "--hostname", "--cache", "-p", "--preview"}


def item_of(args):
    """The one issue, PR or comment `gh <args>` names, with its repo, or None
    when it names none, more than one, or not plainly."""
    if args[0] == "api":
        found = [m for m in map(API_OBJECT.search, args[1:]) if m]
        if len(found) != 1:
            return None
        repo, kind, number = found[0].groups()
        return "%s %s %s" % (repo, "comment" if kind == "comments" else "item", number)
    repo, names, j = "", [], 2
    while j < len(args):
        flag, eq, val = args[j].partition("=")
        if flag.startswith("-"):
            if not eq and j + 1 < len(args) and not args[j + 1].startswith("-"):
                j += 1
                val = args[j]
            if flag in ("-R", "--repo"):
                repo = val
        else:
            names.append(args[j])
        j += 1
    if len(names) != 1:
        return None
    m = re.match(r"^https://github\.com/([^/]+/[^/]+)/(?:issues|pull)/(\d+)$", names[0])
    repo, number = m.groups() if m else (repo, names[0])
    return "%s item %s" % (repo, number)


def gh_record(args, sh):
    """A record when `gh <args>` is a GitHub write, else None."""
    if not args:
        return None
    sub, act = args[0], (args[1] if len(args) > 1 else "")
    fields, files, stdin, values = [], [], False, []
    if sub in ("issue", "pr") and act in GH_DENYLIST_ACTS:
        # Every act the denylist reads can carry text, but `gh issue` has no
        # review or merge.
        marker = sub == "pr" or act not in ("review", "merge")
        closes = act in ("close", "reopen")
        rest = args[2:]
        has_body, paths = False, []
        for j, a in enumerate(rest):
            nxt = rest[j + 1] if j + 1 < len(rest) else None
            flag, eq, val = a.partition("=")
            if flag in GH_TEXT_FLAGS and (eq or nxt is not None) and \
                    not (sub == "issue" and flag in ("-H", "-s")):
                fields.append((GH_TEXT_FLAGS[flag], val if eq else nxt))
                if GH_TEXT_FLAGS[flag] in ("body", "comment"):
                    values.append(val if eq else nxt)
            given = val if eq else nxt
            if a in ("--body", "-b") or a.startswith(("--body=", "-b=")):
                # `gh pr merge --body ""` blanks the text: there is no body.
                has_body = has_body or act != "merge" or bool(given)
            elif closes and flag in ("--comment", "-c"):
                has_body = has_body or bool(given)
            elif a in ("--body-file", "-F"):
                has_body = True
                if nxt is not None:
                    paths.append(nxt)
            elif a.startswith(("--body-file=", "-F=")):
                has_body = True
                paths.append(a.split("=", 1)[1])
        approve = (sub == "pr" and act == "review"
                   and any(a in ("--approve", "-a") or a.startswith("--approve=")
                           for a in rest))
        paths = [sh.path(p) for p in paths]
        files = [("body", p) for p in paths if p != "-"]
        stdin = "-" in paths
        edits = item_of(args) if act == "edit" else None
    elif sub == "api":
        rest = args[1:]
        method = body_field = False
        method_given = None
        paths = []
        any_field = False
        j = 0
        while j < len(rest):
            a = rest[j]
            nxt = rest[j + 1] if j + 1 < len(rest) else ""
            if a in ("-X", "--method"):
                method_given = nxt.upper()
                j += 2
                continue
            if a.startswith("--method="):
                method_given = a.split("=", 1)[1].upper()
            elif a.startswith("-X") and not a.startswith("--"):
                method_given = a[2:].lstrip("=").upper()
            elif a in ("-f", "-F", "--field", "--raw-field") or \
                    a.startswith(("--field=", "--raw-field=", "-f=", "-F=")):
                if "=" in a and a.startswith("--") or a[:3] in ("-f=", "-F="):
                    flag, _, kv = a.partition("=")
                    step = 1
                else:
                    flag, kv, step = a, nxt, 2
                key, _, val = kv.partition("=")
                any_field = True
                typed = flag in ("-F", "--field")
                if typed and val.startswith("@"):
                    src = val[1:]
                    if src == "-":
                        stdin = True
                    else:
                        files.append((key, sh.path(src)))
                else:
                    fields.append((key, val))
                if key == "body":
                    body_field = True
                    if typed and val.startswith("@"):
                        paths.append(val[1:])
                    else:
                        values.append(val)
                j += step
                continue
            elif a == "--input" or a.startswith("--input="):
                src = a.split("=", 1)[1] if "=" in a else nxt
                if src == "-":
                    stdin = True
                elif src:
                    files.append(("input", sh.path(src)))
                if "=" not in a:
                    j += 2
                    continue
            elif a in API_VALUE_FLAGS:
                j += 2
                continue
            j += 1
        method = (method_given in WRITE_METHODS) if method_given else False
        writes = (method_given in WRITE_METHODS or method_given == "DELETE"
                  or (method_given is None and (any_field or files or stdin)))
        if not writes:
            return None
        marker = bool(any(API_PATH.search(a) for a in rest)
                      and (method or body_field))
        has_body, approve = body_field, False
        paths = [sh.path(p) for p in paths]
        edits = item_of(args) if method_given == "PATCH" else None
    else:
        return None
    return record(marker=marker, approve=approve, has_body=has_body,
                  paths=paths, fields=fields, files=files, stdin=stdin,
                  values=[expand(v, sh.vars) for v in values], shell=sh.child(),
                  at=len(sh.trace), edits=edits and expand(edits, sh.vars))


GIT_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace",
                  "--exec-path", "--config-env"}
PUSH_VALUE_OPTS = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}


def git_push_record(args, shell_vars):
    """A record when `git <args>` is a push, naming the refs it creates."""
    cwd, i = None, 0
    while i < len(args) and args[i].startswith("-"):
        if args[i] in GIT_VALUE_OPTS:
            if args[i] == "-C" and i + 1 < len(args):
                cwd = expand(args[i + 1], shell_vars)
            i += 2
        else:
            i += 1
    if i >= len(args) or args[i] != "push":
        return None
    positional, rest, j = [], args[i + 1:], 0
    while j < len(rest):
        a = rest[j]
        if a in PUSH_VALUE_OPTS:
            j += 2
            continue
        if not a.startswith("-"):
            positional.append(a)
        j += 1
    fields, branch = [], False
    refspecs = positional[1:]
    if not refspecs:
        branch = True
    for spec in refspecs:
        spec = spec.lstrip("+")
        dst = spec.split(":", 1)[1] if ":" in spec else spec
        if dst in ("HEAD", "@", ""):
            branch = True
        else:
            fields.append(("pushed ref", dst))
    return record(marker=False, fields=fields, branch=branch, cwd=cwd)


# ── Text written by the same command ────────────────────────────────────────
# Each pipeline that may change a file leaves one trace entry, in order:
#   "outs"   {path: how}: "new" text, text "added", or the file "edited"
#   "ins"    [paths it copies text from]
#   "texts"  [text the command itself holds: arguments, heredocs, programs]
#   "live"   the item whose body it fetches (`item_of`), or None
#   "code"   the program an interpreter runs, or None
#   "names"  [paths that program or its arguments name]
#   "said"   [(that program's text or an argument, does the identity check read it?)]
#   "touch"  {paths, or patterns of them, a command not understood may change}
#   "plain"  bool: every command in it is understood
# `origin` walks them back from a write to where its body came from, and raises
# Unclear at the first step not understood, so the write stays blocked. Nothing
# here runs a command; it only reads files.
PROGRAM = re.compile(r"^(?:python[0-9.]*|node|ruby)(?:\.exe)?$")
SCRIPT = re.compile(r"\.(?:py|js|mjs|cjs|rb)$")
READERS = {"cat", "grep", "wc", "head", "tail", "diff", "ls", "test", "[", "[[",
           "echo", "printf", "stat", "file", "cmp", "sha256sum", "gh"}
# Data that can hold other people's marked text, so never a body's source.
DATA_FILE = re.compile(r"\.(?:json|jsonl|ndjson|csv|tsv|log)$", re.I)
API_OBJECT = re.compile(
    r"^/?repos/([^/]+/[^/]+)/(?:issues/|pulls/)?(issues|pulls|comments)/((?!comments$)[^/?]+)$")
LONE_PATH = re.compile(r"'[~/][^\s']*'|\"[~/][^\s\"]*\"")
STRING = re.compile(r"'([^'\n]{1,300})'|\"([^\"\n]{1,300})\"")
VAR_FROM_COMMAND = re.compile(r"(?:^|[\s;&|(])([A-Za-z_][A-Za-z0-9_]*)=\$\(")
# Text the shell would still fill in, and a path that is a pattern.
UNFILLED = re.compile(r"\$[A-Za-z_({]|`")
PATTERN = re.compile(r"[$`*?\[\]{}]")
# One `s` command of sed, which keeps every line it does not match.
SED_S = re.compile(
    r"\s*s([^\w\s\\])((?:\\.|(?!\1)[^\\])*)\1((?:\\.|(?!\1)[^\\])*)\1([gIi0-9]*)\s*(?:[;\n]|$)", re.S)
# Shell words after which a command may not run, or runs out of order.
UNSURE = {"if", "while", "until", "for", "case", "select", "function"}
# Commands that do a job, not ask a question: what follows their `&&` runs.
JOBS = {"cd", "cp", "mv", "rm", "mkdir", "cat", "echo", "printf", "tee", "sed", "export", "gh"}
CODE_READS = re.compile(r"read|load")
CODE_WRITES = re.compile(
    r"writ|dump|save|['\"][wax]b?\+?['\"]|replace|rename|copy|subprocess|system|spawn|exec|truncate")
STREAMS = re.compile(r"\b(?:stdout|stderr)\.(?:buffer\.)?write\b")
MAX_READ = 1 << 20
TAIL = 800  # a body's footer is near its end
TRACE_SECONDS = 3.0  # of the hook's 10; past it nothing more is traced


class Unclear(Exception):
    """A step the hook does not understand made the body."""


def small_text(path):
    """A regular file's text, or None; never a device, pipe, network share or
    huge file."""
    try:
        if (re.match(r"^/(?:proc|sys|dev)/", path) or NETWORK.match(path)
                or not os.path.isfile(path)
                or os.path.getsize(path) > MAX_READ):
            return None
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except (OSError, ValueError):
        return None


def fetches_body(args):
    """The item whose body, and nothing else, `gh <args>` prints, or None."""
    given = {}
    for j, a in enumerate(args):
        flag, eq, val = a.partition("=")
        if a in ("--json", "--jq", "-q") and j + 1 < len(args):
            given[a] = args[j + 1]
        elif eq and flag in ("--json", "--jq"):
            given[flag] = val
    if not re.match(r"^\.body(?:\s*//\s*(?:\"\"|empty))?$",
                    given.get("--jq", given.get("-q", ""))):
        return None
    if args[0] in ("issue", "pr"):
        return item_of(args) if args[1:2] == ["view"] and given.get("--json") == "body" else None
    return item_of(args) if args[0] == "api" else None


def keeps_footer(pattern, flags, extended):
    """Does `s/pattern/.../flags` leave every agent's footer its marker? Tried
    on the footers themselves; False for a pattern Python may read otherwise."""
    if ("[:" in pattern or len(pattern) > 300 or UNFILLED.search(pattern)
            or re.search(r"\\[<>`']|\\[A-Zac-mo-rt-vx-z]", pattern)):
        return False
    if not extended:  # in a basic pattern `\\(` groups and `(` is itself
        pattern = re.sub(
            r"\\\\|\\([(){}+?|])|\[\^?\]?[^\]]*\]|\\.|([(){}+?|])",
            lambda m: m.group(1) or ("\\" + m.group(2) if m.group(2) else m.group(0)),
            pattern, flags=re.S)
    if re.search(r"\)\s*[*+?{]", pattern) or len(re.findall(r"[*+?{]", pattern)) > 3:
        return False  # slow to try
    try:
        rx = re.compile(pattern, re.I if re.search("[iI]", flags) else 0)
    except (re.error, OverflowError):
        return False
    return all(TOKEN in rx.sub("\0", lead + FOOTER.replace("Claude Code", agent),
                                  0 if re.search(r"[g\d]", flags) else 1)
               for agent in ("Claude Code", "Codex") for lead in ("", "> ", "- "))


def sed_parts(args, sh):
    """(files, the text it puts in, in place?) of a sed that only substitutes
    and leaves the footer alone, else None."""
    files, scripts, added, in_place, j = [], [], [], False, 0
    extended = "-E" in args or "-r" in args
    while j < len(args):
        a = args[j]
        if a == "-e" and j + 1 < len(args):
            j += 1
            scripts.append(args[j])
        elif re.match(r"^(?:-i(?:\.\w+)?|--in-place(?:=\.\w+)?)$", a):
            in_place = True
        elif a.startswith("-") and a not in ("-E", "-r", "-"):
            return None
        elif a != "-":
            files.append(a)
        j += 1
    if not scripts and files:
        scripts.append(files.pop(0))
    if "" in args:
        return None
    for script in scripts:
        script, at = expand(script, sh.vars), 0
        while at < len(script):
            m = SED_S.match(script, at)
            if not m or not keeps_footer(m.group(2), m.group(4), extended):
                return None
            added.append(m.group(3))
            at = m.end()
    return (files, added, in_place) if scripts else None


def note_command(words, redirs, texts, sh, hidden=False):
    """Add one simple command to the pipeline being read. `hidden`: it takes
    arguments not seen here (xargs)."""
    if sh.pipe is None:
        sh.pipe = {"outs": {}, "ins": [], "texts": [], "live": None, "code": None,
                   "names": [], "touch": set(), "plain": True, "said": []}
    entry = sh.pipe

    def paths(given, written=False):
        found = [sh.path(a) for a in given]
        for a, p in zip(given, found):
            if PATTERN.search(expand(a, sh.vars)):
                entry["plain"] = False
                if written:
                    entry["touch"].add(p)
        return found

    for op, target in redirs:
        if op in (">", ">>", ">|", "&>", "&>>"):
            entry["outs"][paths([target], True)[0]] = "added" if op.endswith(">>") else "new"
        elif op == "<":
            entry["ins"] += paths([target])
        elif op == "<<<":
            entry["texts"].append(expand(target, sh.vars))
    entry["texts"] += texts
    if not words or hidden:
        entry["plain"] = entry["plain"] and not redirs and not hidden
        if hidden:
            entry["touch"].add("*")
        return
    base, args = words[0].rsplit("/", 1)[-1], words[1:]
    plain = [a for a in args if not a.startswith("-")]
    if base == "gh":
        live = fetches_body(args or [""])
        entry["live"] = expand(live, sh.vars) if live else None
        entry["plain"] = entry["plain"] and bool(live)
    elif PROGRAM.match(base) or SCRIPT.search(base):
        code = list(texts)
        del entry["texts"][len(entry["texts"]) - len(texts):]
        plain += [a.partition("=")[2] for a in args if re.match(r"^--?[\w-]+=.", a)]
        files = plain if PROGRAM.match(base) else [words[0]] + plain
        for j, a in enumerate(args):
            if a in ("-c", "-e") and j + 1 < len(args):
                code.append(args[j + 1])
        if files and SCRIPT.search(files[0]):
            code.append(small_text(sh.path(files[0])) or "")
            if not code[-1].strip():
                entry["plain"] = False  # not written yet, so not seen
        code = "\n".join(code)
        named = [a or b for a, b in STRING.findall(code)][:200]
        entry["code"] = (entry["code"] or "") + code + "\n"
        given = [expand(a, sh.vars) for a in args]
        if any(UNFILLED.search(a) for a in given):
            entry["plain"] = False
        # A path a program opens, or is given, names folders on this machine,
        # so the identity check does not read one that stands alone.
        code = expand(code, sh.vars)
        entry["said"] += [(code, False), (LONE_PATH.sub("''", code), True)] + [
            (t, not re.match(r"^\S*/\S*$", t))
            for t in given + list(sh.vars.values()) if t not in code]
        entry["names"] += [sh.path(w) for w in files + named
                           if "\0" not in w and not PATTERN.search(expand(w, sh.vars))]
    elif base in ("cp", "mv") and len(plain) > 1 and all(
            re.match(r"^-[afprv]+$", a) for a in args if a.startswith("-")):
        dest = paths(plain[-1:], True)[0]
        sources = paths(plain[:-1])
        into = plain[-1].endswith("/") or (
            not NETWORK.match(dest) and os.path.isdir(dest))
        for src in sources:
            entry["outs"][os.path.join(dest, os.path.basename(src)) if into else dest] = "new"
        entry["ins"] += sources
    elif base == "tee":
        how = "added" if "-a" in args or "--append" in args else "new"
        entry["outs"].update((p, how) for p in paths(plain, True))
    elif base == "cat":
        entry["ins"] += paths(plain)
    elif base == "sed" and sed_parts(args, sh):
        files, added, in_place = sed_parts(args, sh)
        entry["texts"] += added
        if in_place:
            entry["outs"].update((p, "edited") for p in paths(files, True))
        else:
            entry["ins"] += paths(files)
    elif base in ("echo", "printf"):
        entry["texts"] += [expand(a, sh.vars) for a in args]
    elif base not in READERS:
        entry["plain"] = False
        for a in args:
            if len(a) < 300 and "\n" not in a and "\0" not in a:
                entry["touch"].add(sh.path(a))
                if base not in ("git", "mkdir"):  # it may work on what is in there
                    entry["touch"].add(sh.path(a) + "/*")
    else:
        entry["plain"] = False


GH_WORD = re.compile(r"(?:^|[\s(/])gh(?:\s|$)")


def sure(steps, top):
    """Does every command of these steps run, in order, before a write that
    comes after it? `top`: they are the whole command, not a part of it."""
    chains, prior, inside, joined = [[]], "", 0, False
    for step in steps:
        if step[0] == "op":
            op = step[1].strip()
            if prior.endswith("$") and op[:1] == "(":
                op, inside = op[1:], inside + 1  # NAME=$(...), split at the `(`
            while inside and op[:1] == ")":
                op, inside = op[1:].strip(), inside - 1
            if op not in ("", ";", "&&", "|"):
                return False
            if op == "&&":
                joined = True
            elif op == ";" or ("\n" in step[1] and not joined):
                chains.append([])
            continue
        words = step[1]
        if words and (words[0] in UNSURE or words[0] in ("{", "!")):
            return False
        chains[-1].append((words, joined))
        prior, joined = (words[-1] if words else ""), False
    # In the chain of the last write, a command that fails stops the write too.
    last = max([n for n, chain in enumerate(chains)
                if top and any(GH_WORD.search(w) for words, _ in chain for w in words)], default=-1)
    for n, chain in enumerate(chains):
        before = []
        for words, joined in chain:
            if joined and n != last and not all(before):
                return False
            before.append(not words or words[0] in JOBS
                          or all(ASSIGN.match(w) and "$(" not in w for w in words)
                          or (words[0] == "git" and words[1:2] and words[1] in
                              ("add", "commit", "push", "fetch", "checkout", "switch")))
    return True


def end_pipeline(sh):
    entry, sh.pipe = sh.pipe, None
    if entry and (entry["outs"] or entry["touch"] or entry["code"] is not None):
        sh.trace.append(entry)


def origin(path, trace, at, item=None, tail=False):
    """(does the text `path` holds before trace entry `at` carry the marker?,
    the files it is made from, the texts it is made from).
    `item`: the item being edited, whose own fetched body is accepted.
    `tail`: the text reaches the body through a program, so only a file that
    ends with the marker counts. Raises Unclear."""
    key = (path, at, item, tail)
    if key not in trace.answers:
        if time.monotonic() > DEADLINE:
            raise Unclear
        trace.answers[key] = walk_back(path, trace, at, item, tail)
    return trace.answers[key]


def touches(pattern, path):
    """May `pattern`, with every `$NAME`, brace or glob matching anything, name
    `path`?"""
    if pattern == path or not PATTERN.search(pattern):
        return pattern == path
    if "$(" in pattern or "`" in pattern:
        return True
    return fnmatch.fnmatchcase(path, re.sub(
        r"\$\{[^}]*\}|\$\w+|\{[^}]*\}|\[[^\]]*\]|[$`\[\]{}]", "*", pattern))


def walk_back(path, trace, at, item, tail):
    marked, files, texts = False, set(), set()
    if not trace.sure:
        raise Unclear
    for i in range(at - 1, -1, -1):
        entry = trace[i]
        how = entry["outs"].get(path)
        named = entry["code"] is not None and (
            path in entry["names"] or os.path.basename(path) in entry["code"])
        if any(touches(t, path) for t in entry["touch"]) or (
                (how or named) and not entry["plain"]):
            raise Unclear
        if not how and not named:
            continue
        if named and not how:
            if not entry["code"].strip():
                raise Unclear
            if not CODE_WRITES.search(STREAMS.sub("", entry["code"])):
                continue  # it only reads the file
        step, more, said = made_by(path, entry, trace, i, item, tail)
        marked |= step
        files |= more
        texts |= said
        if how == "new" or (named and not how and not CODE_READS.search(entry["code"])):
            return marked, files, texts
        # Added to, or edited in place: what it held before is still there.
    text = small_text(path)
    if text is not None:
        files.add(path)
        marked |= not DATA_FILE.search(path) and TOKEN in (text[-TAIL:] if tail else text)
    elif os.path.lexists(path) or not files | texts:
        raise Unclear  # unreadable, or nothing in the command makes it
    return marked, files, texts


def made_by(path, entry, trace, i, item, tail):
    """`origin` of the text one trace entry puts in `path`."""
    if any(UNFILLED.search(t) for t in entry["texts"]):
        raise Unclear
    texts = {(t, True) for t in entry["texts"]} | set(entry["said"])
    marked = bool(item) and entry["live"] == item and entry["code"] is None
    files = set()
    for p in entry["ins"]:
        found, more, said = origin(p, trace, i, item, tail)
        marked |= found and entry["code"] is None
        files |= more
        texts |= said
    if entry["code"] is not None:
        marked |= TOKEN in entry["code"]
        for p in dict.fromkeys(entry["names"]):
            if p == path or SCRIPT.search(p) or not (
                    os.path.exists(p) or any(p in e["outs"] for e in trace[:i])):
                continue
            found, more, said = origin(p, trace, i, None, True)
            marked |= found and bool(CODE_READS.search(entry["code"]))
            files |= more
            texts |= said
    return marked, files, texts


def value_origin(value, rec):
    """`origin` of an inline body that holds `$(...)`."""
    marked, files, texts, rest = False, set(), set(), value
    for inner in substitutions(value):
        rest = rest.replace("$(%s)" % inner, "", 1)
        sh = rec["shell"].child()
        sh.trace = Trace(sh.trace[:rec["at"]], sh.trace.sure)
        heredocs = []
        stripped = strip_heredocs(inner, heredocs)
        try:
            steps = split_commands(tokenize(inner if stripped is None else stripped),
                                   heredocs)
        except ValueError:
            raise Unclear from None
        # One pipeline only, its output captured under a name no file has.
        if any(s[0] == "op" and s[1] != "|" for s in steps):
            raise Unclear
        for s in steps:
            if s[0] == "cmd":
                note_command(s[1], s[2], s[3], sh)
        if not sh.pipe:
            raise Unclear
        sh.pipe["outs"]["\0"] = "new"
        end_pipeline(sh)
        found, more, said = origin("\0", sh.trace, len(sh.trace), rec["edits"])
        marked |= found
        files |= more
        texts |= said
    if UNFILLED.search(rest):
        raise Unclear
    return marked, files, texts | {(rest, True)}


def traces(rec):
    """Is this write's body made, by steps all understood, from marked text?
    Then the denylist reads what it is made from."""
    if rec["shell"] is None:
        return False
    marked, files, texts = False, set(), set()
    for made in ([origin(p, rec["shell"].trace, rec["at"], rec["edits"])
                  for p in rec["paths"] if p != "-" and "$" not in p]
                 + [value_origin(v, rec) for v in rec["values"]]):
        marked |= made[0]
        files |= made[1]
        texts |= made[2]
    if not marked or any(p == "-" or "$" in p for p in rec["paths"]):
        return False
    found = [("body", small_text(p)) for p in sorted(files)]
    if sum(len(t or "") for _, t in found) > 2 * MAX_READ:
        return False
    check_denylist(found)
    for identity in (True, False):
        check_denylist([("body", t) for t, own in sorted(texts) if own == identity],
                       identity=identity)
    return True


def analyze(text, sh, depth=0):
    """Every GitHub write in a shell command, as records."""
    if depth > 4:
        return regex_records(text)
    heredocs = []
    stripped = strip_heredocs(text, heredocs)
    try:
        tokens = tokenize(text if stripped is None else stripped)
    except ValueError:
        return regex_records(text)
    records = []
    # A backtick span may cross words, so it is cut from the text, not a word.
    # A heredoc with a quoted delimiter is plain text: no span in it runs.
    # Unless a shell may read it: then it is checked as before.
    fed = any(t.rsplit("/", 1)[-1] in SHELLS for t in tokens)
    for part in ([text] if stripped is None or fed else
                 [stripped] + [b for b, quoted in heredocs if not quoted]):
        for span in part.split("`")[1:-1:2]:  # an unpaired backtick opens none
            records += analyze(span, sh.child(), depth + 1)
    # `NAME=$(...)` unquoted is split at the `(`; keep its command's text.
    from_command = {}
    whole = text if stripped is None else stripped
    for m in VAR_FROM_COMMAND.finditer(whole):
        inner = substitutions(whole[m.end() - 2:], first=True)
        if inner:
            from_command.setdefault(m.group(1), []).append("$(%s)" % inner[0])
    outer = []
    steps = split_commands(tokens, heredocs if stripped is not None else ())
    sh.trace.sure = sh.trace.sure and sure(steps, depth == 0)
    for step in steps:
        if step[0] == "op":
            if step[1] != "|":
                end_pipeline(sh)
            for ch in step[1]:
                if ch == "(":
                    outer.append((sh.cwd, sh.pipe))
                    sh.pipe = None
                elif ch == ")" and outer:
                    sh.cwd, sh.pipe = outer.pop()
            continue
        _, words, redirs, texts = step
        for w in words:
            for inner in substitutions(w):
                records += analyze(inner, sh.child(), depth + 1)
        i = 0
        while True:
            while i < len(words) and ASSIGN.match(words[i]):
                name, _, value = words[i].partition("=")
                sh.vars[name] = (from_command[name].pop(0)
                                 if value == "$" and from_command.get(name)
                                 else expand(value, sh.vars))
                i += 1
            if i < len(words) and words[i] in WRAPPERS:
                i += 1
                while i < len(words) and words[i].startswith("-"):
                    i += 1
                continue
            break
        note_command(words[i:], redirs, texts, sh, hidden="xargs" in words[:i])
        if i >= len(words):
            continue
        cmd0, args = words[i], words[i + 1:]
        base = cmd0.rsplit("/", 1)[-1]
        if cmd0 == "export":
            for a in args:
                if ASSIGN.match(a):
                    name, _, value = a.partition("=")
                    sh.vars[name] = expand(value, sh.vars)
        elif cmd0 == "cd":
            where = [a for a in args if a == "-" or not a.startswith("-")] or ["~"]
            where = native(expand(where[0], sh.vars))
            if where == "-":
                sh.cwd, sh.last = sh.last, sh.cwd
            elif "$" not in where:
                sh.last = sh.cwd
                sh.cwd = os.path.normpath(os.path.join(sh.cwd, where))
        elif base in SHELLS:
            for j, a in enumerate(args):
                if re.match(r"^-[A-Za-z]*c[A-Za-z]*$", a) and j + 1 < len(args):
                    records += analyze(args[j + 1], sh.child(), depth + 1)
                    break
        elif cmd0 == "eval":
            records += analyze(" ".join(args), sh, depth + 1)
        elif base == "gh":
            rec = gh_record(args, sh)
            if rec:
                records.append(rec)
        elif base == "git":
            rec = git_push_record(args, sh.vars)
            if rec:
                records.append(rec)
    end_pipeline(sh)
    return records


raw = os.environ.get("GITHUB_WRITE_MARKER_EVENT", "")
try:
    event = json.loads(raw)
    if not isinstance(event, dict):
        raise ValueError("not an object")
except Exception as exc:
    sys.stderr.write("github-write-marker: WARNING — the hook input is not a JSON "
                     "object (%s); allowing the call unchecked.\n" % exc.__class__.__name__)
    allow()

agent_env = os.environ.get("AGENT_NAME")
transcript = event.get("transcript_path")
if agent_env is None and (
        (isinstance(transcript, str) and "/.codex/" in transcript.replace("\\", "/"))
        or (os.environ.get("PLUGIN_ROOT") and not os.environ.get("CLAUDE_PROJECT_DIR"))):
    FOOTER = "<sub>🤖 Written by Codex on behalf of @Adam-S-Daniel</sub>"

tool = event.get("tool_name")
tool_input = event.get("tool_input")
if not isinstance(tool, str) or not isinstance(tool_input, dict):
    allow()

# ── MCP ────────────────────────────────────────────────────────────────────
def strings(value, name):
    if isinstance(value, str):
        yield name, value
    elif isinstance(value, dict):
        for k, v in value.items():
            if name == "" and k in ("owner", "repo"):
                continue
            yield from strings(v, "%s.%s" % (name, k) if name else str(k))
    elif isinstance(value, list):
        for v in value:
            yield from strings(v, name)


gm = MCP_GITHUB.match(tool)
if gm and not MCP_READ.search(gm.group(1)):
    check_denylist(list(strings(tool_input, "")))

m = MCP_TOOL.match(tool)
if m:
    ev = tool_input.get("event")
    if isinstance(ev, str) and ev.strip().upper() == "APPROVE":
        block_approve()
    body = tool_input.get("body")
    if isinstance(body, str) and body.strip() and TOKEN not in body:
        block("this %s" % m.group(1))
    allow()

if tool not in ("Bash", "exec_command", "shell", "local_shell"):
    allow()

# ── Bash ───────────────────────────────────────────────────────────────────
cmd = tool_input.get("command", tool_input.get("cmd"))
if isinstance(cmd, list) and all(isinstance(w, str) for w in cmd):
    cmd = shlex.join(cmd)
if not isinstance(cmd, str):
    allow()

cwd = event.get("cwd") if isinstance(event.get("cwd"), str) else ""
try:
    records = analyze(cmd, Shell(cwd))
except Exception:
    records = regex_records(cmd)  # a tokenizer fault fails toward checking
if not records:
    allow()

# ── The privacy denylist, over every write's user-visible fields ──────────
fields = [f for r in records for f in r["fields"]]
for r in records:
    for name, path in r["files"]:
        text = read_text(path, cwd)
        if text is not None:
            fields.append((name, text))
    if r["branch"]:
        where = r["cwd"] if r["cwd"] and os.path.isabs(r["cwd"]) else (
            os.path.join(cwd, r["cwd"]) if r["cwd"] else cwd)
        fields.append(("pushed branch", current_branch(where)))
if any(r["stdin"] for r in records):
    bodies = []
    if strip_heredocs(cmd, bodies) is None:
        fields.append(("command", cmd))
    else:
        fields.append(("body", "\n".join(b for b, _ in bodies)))
check_denylist(fields)

records = [r for r in records if r["marker"]]
if not records:
    allow()

if any(r["approve"] for r in records):
    block_approve()

if TOKEN in cmd:
    allow()

unreadable = []
for path in [p for r in records for p in r["paths"]]:
    if path == "-":
        unreadable.append((path, "the body comes from stdin, which the hook "
                           "cannot read; put the marker in the command text "
                           "(the heredoc)"))
        continue
    if "$" in path:
        unreadable.append((path, "it holds a shell variable the hook could "
                           "not resolve"))
        continue
    full = path
    if cwd and not os.path.isabs(full):
        full = os.path.join(cwd, full)
    try:
        with open(full, encoding="utf-8", errors="replace") as fh:
            if TOKEN in fh.read():
                allow()
    except Exception as exc:
        unreadable.append((full, "it could not be read (%s)" % exc.__class__.__name__))

records = [r for r in records if r["has_body"]]
if not records:
    allow()

DEADLINE = time.monotonic() + TRACE_SECONDS
try:
    if all([traces(r) for r in records]):
        allow()
except Exception:  # Unclear, too deep or too slow: it stays blocked
    pass

if unreadable:
    block_unreadable(unreadable)
block("this GitHub write")
PY

if [ "$rc" -eq 2 ]; then
    exit 2
fi
if [ "$rc" -ne 0 ]; then
    echo "github-write-marker: WARNING — the check exited $rc without a verdict; allowing the call unchecked." >&2
fi
exit 0
