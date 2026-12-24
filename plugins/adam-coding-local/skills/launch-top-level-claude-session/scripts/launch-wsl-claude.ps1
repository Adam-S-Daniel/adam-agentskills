<#
.SYNOPSIS
  Launch a detached, interactive Claude Code session inside WSL from Windows.

.DESCRIPTION
  Opens a new Windows Terminal window running `claude` inside a WSL distro, rooted at
  -Dir. By default opens a brand-new session via --session-id (bypasses the agents-view
  landing). If -Prompt is given, seeds an interactive session with that prompt instead
  (no -p, so it stays open). See the skill's SKILL.md for the prerequisites (directory
  trust, remoteControlAtStartup) and the reasons behind each choice.

.EXAMPLE
  .\launch-wsl-claude.ps1 -Dir /home/<user>/repos/GHA-bench
.EXAMPLE
  .\launch-wsl-claude.ps1 -Dir /home/<user>/repos/GHA-bench -Prompt "Stand by for instructions."
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory = $true)] [string] $Dir,   # WSL path, e.g. /home/<user>/repos/GHA-bench
  [string] $Prompt,                               # optional initial prompt -> initial-prompt mode
  [string] $PromptFile,                           # optional WSL path; the session is told to read it
  [string] $Distro = 'Ubuntu',                    # WSL distro
  [switch] $RemoteControl,                        # optional: adds --remote-control (no name)
  [string] $RemoteControlName,                    # optional: adds --remote-control <name>
  [switch] $NoWindowsTerminal,                    # fallback: bare wsl.exe (malformed TTY - avoid)
  [switch] $PrintArgs                             # test hook: print the final command line(s)
                                                   # instead of launching anything
)

. (Join-Path $PSScriptRoot 'launch-session0-task.ps1')
$session0 = -not $NoWindowsTerminal -and (Get-LaunchSessionId -DryRun ([bool] $PrintArgs)) -eq 0

# wt.exe re-parses its OWN command line and treats an unescaped ';' as a
# subcommand separator (new-tab) - even when the ';' sits inside an argument
# that already arrived as a single, correctly quoted Win32 argv element. Only
# wt's own documented escape protects it: a literal backslash before the
# semicolon (`\;`). Apply this ONLY to arguments headed for wt.exe - the
# -NoWindowsTerminal fallback below invokes wsl.exe directly, with no wt
# tokenizer to strip the backslash back out again.
function ConvertTo-WtEscaped {
  param([string] $Value)
  $Value -replace ';', '\;'
}

# Start-Process -ArgumentList joins array elements with plain spaces and does
# NOT quote them, so a multi-word prompt (or one containing '"') would arrive
# at the child as several argv entries instead of one. This reproduces the
# quoting rules the Win32 C runtime uses to parse a command line back into
# argv (CommandLineToArgvW): backslashes are only special immediately before
# a quote or the end of the string, where they must be doubled, and an
# embedded quote is escaped with one extra backslash.
function ConvertTo-WindowsCommandLineArg {
  param([string] $Value)
  if ($Value.Length -gt 0 -and $Value -notmatch '[\s"]') {
    return $Value
  }
  $sb = [System.Text.StringBuilder]::new()
  [void] $sb.Append('"')
  $i = 0
  while ($i -lt $Value.Length) {
    $backslashes = 0
    while ($i -lt $Value.Length -and $Value[$i] -eq '\') {
      $backslashes++
      $i++
    }
    if ($i -eq $Value.Length) {
      [void] $sb.Append('\' * ($backslashes * 2))
    }
    elseif ($Value[$i] -eq '"') {
      [void] $sb.Append('\' * ($backslashes * 2 + 1))
      [void] $sb.Append('"')
      $i++
    }
    else {
      [void] $sb.Append('\' * $backslashes)
      [void] $sb.Append($Value[$i])
      $i++
    }
  }
  [void] $sb.Append('"')
  return $sb.ToString()
}

# Resolve the absolute claude binary path inside WSL. `command -v claude` often comes
# back empty over `wsl.exe` (PATH from ~/.local/bin isn't set in that shell), so fall
# back to known install locations before giving up.
$resolver = 'command -v claude || for p in "$HOME/.local/bin/claude" "$HOME/.claude/local/claude" /usr/local/bin/claude /usr/bin/claude; do [ -x "$p" ] && echo "$p" && break; done'
$claude = wsl.exe -d $Distro -- bash -lc $resolver 2>$null | Select-Object -First 1
if ($claude) { $claude = $claude.Trim() }
if (-not $claude) {
  Write-Error "claude not found in WSL distro '$Distro' - is Claude Code installed there?"
  exit 1
}

if ($Prompt -and $PromptFile) {
  [Console]::Error.WriteLine('Pass -Prompt or -PromptFile, not both.')
  exit 2
}
$windowsPromptFile = $null # Own only files created by this invocation.
if ($session0 -and $Prompt) {
  if ($PrintArgs) { $PromptFile = '/tmp/launch-claude-prompt-<guid>.txt' }
  else {
    $windowsPromptFile = Join-Path ([IO.Path]::GetTempPath()) ('launch-claude-prompt-' + [guid]::NewGuid().ToString() + '.txt')
    [IO.File]::WriteAllText($windowsPromptFile, $Prompt, (New-Object Text.UTF8Encoding($false)))
    $PromptFile = wsl.exe -d $Distro -- wslpath -u $windowsPromptFile | Select-Object -First 1
    if ($LASTEXITCODE -ne 0 -or -not $PromptFile) {
      Remove-Item -LiteralPath $windowsPromptFile -ErrorAction SilentlyContinue
      throw 'Could not convert the temporary prompt path for WSL.'
    }
    $PromptFile = $PromptFile.Trim()
  }
  $Prompt = ''
}
if ($PromptFile) {
  # A long prompt travels as a path the session reads, not as argv text that
  # wt.exe, Win32 quoting and wsl.exe each get a chance to re-split.
  $Prompt = "Read the file $PromptFile and follow the instructions in it."
}

# Build the claude argument list.
$claudeArgs = @()
if ($RemoteControlName) { $claudeArgs += @('--remote-control', $RemoteControlName) }

if ($Prompt) {
  # Initial-prompt mode. The WHOLE prompt must be ONE argument, or Claude only receives
  # the first word. No -p/--print, so the session stays interactive after the first turn.
  $claudeArgs += $Prompt
  $mode = 'initial-prompt'
}
else {
  # Default: open a fresh session directly by id (skips the agents-view landing).
  $claudeArgs += @('--session-id', [guid]::NewGuid().ToString())
  $mode = 'session-id'
}
# `--remote-control [name]` takes an OPTIONAL value, so a bare flag goes LAST:
# anywhere earlier it would swallow the prompt as the session's name.
if ($RemoteControl -and -not $RemoteControlName) { $claudeArgs += '--remote-control' }

# Give the new session the FULL login PATH (/snap/bin -> pwsh, ~/.bun/bin -> bun,
# ~/.npm-global/bin, ~/.dotnet, ~/.local/bin, ...) so the agent's subprocesses don't fail
# with "pwsh: command not found". Capture it from an interactive login shell in the distro
# (`bash -lic` - bun/npm-global are added in ~/.bashrc, which plain `-lc` skips) and inject
# it with `env PATH=...`. Do NOT wrap claude in an interactive shell: that grabs the
# ConPTY's process group and the claude TUI exits immediately. `env` is a transparent exec,
# so claude stays a direct child holding the ConPTY (like the working bare-claude launch).
$loginPath = (wsl.exe -d $Distro -- bash -lic 'printf %s "$PATH"' 2>$null | Select-Object -First 1)
$pathArg = if ($loginPath) { "PATH=$loginPath" } else { "PATH=$env:PATH" }
# The same `env` also clears CLAUDE_CODE_CHILD_SESSION and sets
# CLAUDE_CODE_FORCE_SESSION_PERSISTENCE=1, in the launched process itself: a
# claude started from another Claude Code session's shell tool inherits the
# child marker, is classified as nested, and is left out of --resume,
# --continue, history and `claude agents`. Never rely on the parent's
# environment for this - WSLENV or Windows Terminal decide what crosses.
$wslArgs = @('-d', $Distro, '--cd', $Dir, '--', 'env', '-u', 'CLAUDE_CODE_CHILD_SESSION',
  'CLAUDE_CODE_FORCE_SESSION_PERSISTENCE=1', $pathArg, $claude) + $claudeArgs

if ($NoWindowsTerminal) {
  # Bare wsl.exe gets a malformed TTY; initial-prompt sessions exit immediately here.
  # No wt.exe involved, so no semicolon escaping - just proper Win32 quoting.
  $cmdLine = ($wslArgs | ForEach-Object { ConvertTo-WindowsCommandLineArg $_ }) -join ' '
  if ($PrintArgs) { Write-Output $cmdLine; return }
  Start-Process wsl.exe -ArgumentList $cmdLine
}
else {
  # Windows Terminal provides a proper ConPTY, which the interactive session needs.
  # Escape ';' for wt's own tokenizer, then quote each argument so a
  # multi-word prompt survives as one argv element.
  $wtArgs = @('wsl.exe') + $wslArgs
  $cmdLine = ($wtArgs | ForEach-Object { ConvertTo-WindowsCommandLineArg (ConvertTo-WtEscaped $_) }) -join ' '
  if ($session0) {
    try { Invoke-LaunchSession0Task -CommandLine $cmdLine -PrintArgs:$PrintArgs }
    catch {
      if ($windowsPromptFile) { Remove-Item -LiteralPath $windowsPromptFile -ErrorAction SilentlyContinue }
      throw
    }
    if (-not $PrintArgs) { Write-Host "Launched detached Claude ($mode) in ${Distro}:${Dir}" }
    return
  }
  if ($PrintArgs) { Write-Output $cmdLine; return }
  # Wait, with a limit, for wt.exe to return: "Launched" is printed only on
  # exit 0. Reading Handle keeps ExitCode readable in Windows PowerShell 5.1.
  $wtProcess = Start-Process wt.exe -ArgumentList $cmdLine -PassThru
  $null = $wtProcess.Handle
  if (-not $wtProcess.WaitForExit(10000)) {
    Write-Host "Unconfirmed: wt.exe had not returned after 10s ($mode, ${Distro}:${Dir}). Check for the new tab."
    return
  }
  if ($wtProcess.ExitCode -ne 0) {
    throw "wt.exe failed (exit $($wtProcess.ExitCode)): Claude was not launched."
  }
}

Write-Host "Launched detached Claude ($mode) in ${Distro}:${Dir}"
