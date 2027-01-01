# Purpose — add-received-from-addresses

Maintenance context only; never loaded at inference.

Previewing or applying email sending identities discovered by the existing workflow.
The PowerShell trigger is a thin wrapper; credentialed service operations remain
in the workflow.

On 2026-10-05, registry-wide PowerShell encoding normalization replaced
typographic dashes in comments and completion messages with ASCII equivalents.
Windows PowerShell 5.1 reads BOM-less UTF-8 as the ANSI codepage; a launcher
parse failure established the need for a registry byte gate. Dispatch behavior
is unchanged.

Eval: deferred with the Fastmail bundle in skills-evals' `DESIGN.md` deliberate
non-coverage table (credentialed live service).

- Prompt-audit fix (adam-agentskills issue #56): see docs/skill-impact.md.
- 2027-01-01: the token lives in fastmail-actions' `mail` environment since [fastmail-actions#70](https://github.com/Adam-S-Daniel/fastmail-actions/pull/70), never as a repository secret; see docs/skill-impact.md.
