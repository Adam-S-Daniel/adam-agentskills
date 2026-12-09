# Purpose — audit-by-tracing

Maintenance context only; never loaded at inference.

## What it is for

Finding defects a system hides, by cutting the review into one-part traces
with a checked result, instead of an open-ended "review it as its new owner"
pass. Promoted from memory-promotion issue #221, on the owner's request of
2026-12-09 that lessons applying beyond one project go into skills.

## Where the numbers come from

The 2026-12-09 comparison of review designs in the owner's continuous
self-improvement project: a frozen snapshot of that project's system, a key
of 32 problems found after the cutoff written in advance by separate agents,
every reported item labeled by a checker agent.

- Eight open-ended runs (three models, medium and extra-high effort) each
  named 1 to 3 of the 32; a quarter to half of each run's items were false
  alarms; extra effort added false alarms, not findings.
- One-part traces returned mostly real, new defects and few wrong ones.
- Cost of one trace: about 200k tokens and 7 minutes on Opus at medium
  effort; checking it, about 130k on Sonnet. These are a pilot's yardstick,
  not limits; the skill says to pilot one trace before a sweep.

## Why `adam-coding-anywhere`

The traces read code, files and CI runs; nothing in it needs the owner's
machine.
