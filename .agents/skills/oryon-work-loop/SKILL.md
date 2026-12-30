---
name: oryon-work-loop
description: "Use for every ORYON coding task: plan, failing check, fix, verify with real evidence, commit, record progress, and resume long unattended work."
---

# Work loop

1. **Ground yourself.** `git status`, current branch (`oryon-v2`), PROGRESS.md. Read the code you will change.
   Do not trust your own earlier notes: re-run the check they mention.
2. **Define done** in one line with a command or observable behaviour.
3. **Fail first.** Add the check and see it fail for the expected reason.
4. **Small change.** One concern per commit. No drive-by rewrites.
5. **Verify** in this order: the new check, nearby tests, full suite at the end of a task group.
6. **Look.** For scenes, characters, UI or audio, capture and inspect a screenshot or recording.
7. **Record** command, output summary, evidence path and commit in PROGRESS.md.

Stuck: after three failed attempts, revert to the last good commit on the branch, write down the
hypotheses you ruled out, and move on. Never hide an error with a bare `except` or an empty catch.
