# Purpose — launch-top-level-claude-session

Maintenance context only; never loaded at inference.

## What it is for

Opening a detached, interactive Claude Code session inside WSL from either
side of the boundary (Windows PowerShell or WSL bash), optionally seeded with
an initial prompt, in a real Windows Terminal ConPTY. It is how one session
hands a task to a fresh one on the same machine.

## Why it is `adam-coding-local`

It drives `wt.exe` and `wsl.exe` on the local machine; nothing about it works
in a hosted session. It is a machine-bound coding skill;
`adam-coding-anywhere` is the cloud-safe one.

## The failure shapes it was hardened against

- **A malformed TTY.** A bare `wsl.exe` spawn gets no proper ConPTY and an
  initial-prompt session exits immediately; hence `wt.exe`.
- **A missing PATH.** `wsl.exe` does not run the login shell's rc files, so
  the agent's subprocesses could not find `pwsh`, `bun`, etc.; hence the
  captured login PATH injected with `env`, not a wrapping interactive shell.
  Memory-promotion issue #115 (2026-11-03) added the `/proc/<pid>/environ`
  check and the rule that PATH is fixed in the launcher, never in the
  repos the session works on.
- **A prompt split by `;` (2026-09-24).** `wt.exe` re-parses its command line
  and treats an unescaped `;` as a new-tab separator even inside a quoted
  argument. Prompts containing `;` opened the real tab with the prompt
  truncated, plus a stray tab trying to execute the remainder
  (`0x80070002`). Both launchers now escape `;` as `\;`, and the `.ps1` quotes
  each argument, because `Start-Process -ArgumentList <array>` does not.
- **A "new top-level session" that was secretly nested (2026-09-25).** Claude
  launches the session from its own Bash/PowerShell tool, which carries
  `CLAUDE_CODE_CHILD_SESSION=1`; a `claude` started from it inherits the
  marker and is excluded from `--resume`, `--continue`, up-arrow history and
  `claude agents` — its transcript is not saved. Measured: a session opened
  with `wt.exe new-tab … claude …` from the Bash tool was nested. Every
  launcher now removes the marker and sets
  `CLAUDE_CODE_FORCE_SESSION_PERSISTENCE=1` in the launched process itself
  (Windows Terminal and WSL decide what crosses from the parent, so the
  parent's environment is never relied on). Source: the Claude Code
  env-vars reference, https://code.claude.com/docs/en/env-vars.
- **Bare `claude` not found in a new `wt.exe` tab (2026-09-25).** The tab
  failed with `0x80070002`; the full path was needed. Every launcher resolves
  it at launch time — never a hard-coded home path.
- **No native-Windows path.** The skill only launched WSL sessions, so a
  "start a new session" request on Windows was improvised by hand — which is
  how both failures above happened. `scripts/launch-claude-session.ps1` is
  that path; its tab script travels as `-EncodedCommand` so no prompt text
  meets `wt.exe`'s `;` tokenizer. A bare `--remote-control` is placed last
  because it takes an optional name and would otherwise swallow the prompt.

- **Windows session 0 cannot activate the Store alias (2026-10-04/05).** A
  launcher inherited session 0 from the wsl-automation Session Keeper's S4U
  task. WSL `wt.exe` failed with "Invalid argument" and PowerShell
  `Start-Process wt.exe` with "Access is denied." A one-off Interactive/Limited
  task now activates the same command in the current user's logged-on session,
  without elevation. Prompt content is stored separately so task XML exposes
  only the prompt-file instruction. Deterministic task-cmdlet stubs cover
  success, startup failure, stale results, and cleanup.
- **BOM-less UTF-8 broke Windows PowerShell 5.1 parsing (2026-10-05).**
  Typographic dashes in `launch-wsl-claude.ps1` were read as Windows-1252.
  PowerShell payloads now use ASCII, and the registry has a byte-level gate
  for non-ASCII `.ps1` content without a UTF-8 BOM.

## Changes

- Prompt-audit fix ([issue #56](https://github.com/Adam-S-Daniel/adam-agentskills/issues/56)):
  the frontmatter description was trimmed to what the skill does and when to
  use it; merge rules and launch quirks it repeated are stated in the body.

## Handing work to a fresh session, not an old one (2026-12-09)

Memory-promotion issue #221: a running session keeps the Claude Code version
it started with, so new work handed to a long-lived session missed fixes the
current version had. The skill now says to compare versions before a handoff
and launch a continuation session that links the old one when it is older.
