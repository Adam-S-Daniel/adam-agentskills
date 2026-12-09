# Purpose — scheduled-task-setup

Maintenance context only; never loaded at inference.

## What it is for

The rules that kept biting when agents set up or changed claude.ai scheduled
tasks (routines) and Claude cloud environments. Promoted from
memory-promotion issue #221, on the owner's request of 2026-12-09 that
lessons applying beyond one project go into skills.

## The failure shapes behind each rule

- **Writes ordered only by a spec file were refused.** Auto mode reads the
  task prompt as the owner's words and a spec file the task reads as data.
- **A paused task became an outage.** An agent disabled a task that starts a
  fresh thread per run; agents cannot re-enable one, and the pause starved a
  loop guard for four days before anyone saw it.
- **Cloud environment variables are readable by every session** in the
  environment and everything it runs, so a secret there is exposed to all of
  them.
- Keeping the real setup in a repo with a stub prompt makes it reviewable and
  versioned; the owner pastes it at claude.ai because agents cannot edit the
  task's settings.

## Why `adam-anything-anywhere`

Scheduled tasks are set up from any surface and are not only for coding
work.
