# Start here

1. Back up `C:\Assistant` and `C:\OryonUnity`.
2. Unzip this pack and copy its contents into the ORYON repo root (`AGENTS.md`, `.agents/`, `docs/agent/`,
   `tools/agent/`, `START_HERE.md`). Antigravity and Goose read `.agents/skills/`.
   For Claude Code, also copy the skill folders to `.claude/skills/`.
3. Commit them on a new branch: `git switch -c oryon-v2`
4. Paste the prompt below into your agent, in the repo folder.

## Master prompt

```
You are the lead engineer on ORYON. Read AGENTS.md, docs/agent/AUDIT.md, ROADMAP.md and PROGRESS.md.
Skills are in .agents/skills. Load the one that fits each task.

Goal: turn ORYON from a tech demo into a reliable, story-driven world whose characters remember, plan,
speak with moving mouths and change because of what the player does. Quality over quantity: finish
Puranadu completely before expanding.

First session: do not write features. Verify each AUDIT item on this machine, record the baseline,
and write a task list for Phase 0 in PROGRESS.md.

Then work through the roadmap task by task without waiting for me:
1. Pick the first unchecked task. State what will prove it works.
2. Write that check and watch it fail.
3. Make the smallest change that passes it. Run the related tests too.
4. Look at the result yourself (screenshot or recording) for anything visual or audible.
5. Commit on oryon-v2, update PROGRESS.md with the command and its real output, continue.

If something fails three times, stop, record what you tried and what you learned, and take another task.
Stop for me only for the "Ask the owner first" list. At the end of each phase, give me a short video,
the check results and what is still broken. Never report success you have not observed.
```

## To resume after a break
```
Read AGENTS.md and docs/agent/PROGRESS.md, check the last "done" item still passes, then continue.
```

## Your part
At the end of each phase, play it yourself. An agent cannot judge whether it is fun, or whether a face
looks right. Keep the laptop plugged in, and review the diff before anything goes to `main`.
