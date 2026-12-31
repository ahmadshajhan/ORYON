# ORYON rules for coding agents

ORYON: a Windows desktop assistant plus a Unity 6 world with AI characters.
Python core (`core/`), Unity C# (`unity_src/`, live project at `C:\OryonUnity`), C++ (`native/`), TS HUD (`hud/`).

## Always
- Read `docs/agent/PROGRESS.md`, then `ROADMAP.md`, then the skill for the task. Check claims against the code.
- One small task at a time: reproduce, write a failing check, fix, run, record, commit.
- "Done" means you ran the check and saw it pass. Paste the real output. "Not tested" is an honest answer.
- Keep Puranadu. Never modify the originals in `D:\3d`.

## Never
- Weaken, skip or delete a test or gate to make it pass.
- Claim AGI or superintelligence, or a number you did not measure.
- Add an asset without recording its source and licence.
- Commit secrets.

## Ask the owner first
Push to `main` or force-push; delete files you did not create; send mail or messages or post anything;
spend money or add a paid service; change the licence.
While waiting, write it under "Blocked" in PROGRESS.md and continue with another task.

## Until the Sarvam results are announced
Work on `oryon-v2`. Leave `main` as it is. Do not publish the preview TTS model's name.
