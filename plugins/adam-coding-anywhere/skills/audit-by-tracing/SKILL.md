---
name: audit-by-tracing
description: Find hidden defects in a system or pipeline by tracing real items through one part at a time, with a second agent checking every finding. Use when asked to audit a system, find what is broken or quietly wrong in it, review whether a pipeline does its job, or compare ways of reviewing one. Not for reviewing a single diff.
---

# Audit by tracing

An open-ended "review this as its new owner" pass finds little and much of
what it finds is wrong. Measured on a frozen snapshot of a real system against
a key of 32 problems found later, eight such runs (three models, medium and
extra-high effort) each named 1 to 3 of the 32, and a quarter to half of each
run's items were false alarms. More effort widened the review and added false
alarms, not findings. One-part traces on the same snapshot returned mostly
real, new defects. The limit is how the task is cut, not the model.

## Procedure

1. **Pick one part.** One lane, pipeline or view: "what the owner is shown",
   "where the spend goes", "how work moves from issue to merge". Not the
   whole system.
2. **Trace real items through it end to end:** inputs, files, runs and
   outputs. Note every place an item is lost, double-counted, stale,
   mislabeled or wrong, each with the file and line, run or record that
   shows it.
3. **Have a second agent check every finding**, on a cheaper model, reading
   the source. It labels each one: real and new, already on record (an open
   issue or an owner decision), false alarm, or undetermined.
4. **Fix or file the confirmed ones in the same sitting.**
5. **Count the outcome with a script**, never by hand.

Pilot one trace before a sweep of many parts. One trace took about 200k
tokens and 7 minutes on Opus at medium effort; checking it, about 130k on
Sonnet. A sweep is a batch: budget it like one.

## Comparing review designs

To test whether one way of reviewing beats another:

- Freeze a snapshot at a cutoff.
- Have separate agents write the key (problems found after the cutoff, and
  which were knowable at it) before any scoring.
- Score the arms under neutral labels; a checker labels every item.
- Compute the counts by script.
- Run each arm more than once: one run per arm shows only a large difference.
