# ORYON audit

Repo state: commit 5c2e9bf (30 Dec 2026). Checked on Linux, without Unity or the D:\3d assets.
Re-check each item on your machine before you fix it.

## Fix first: security
1. **Any website can connect to the assistant.** `core/app.py:1848` accepts every WebSocket with no
   origin or token check. Verified: a connection from a foreign origin was accepted.
2. **That connection can approve actions.** `core/app.py:1901` handles `confirm_latest`, which approves
   every pending confirmation and defaults to `approved = true`. With item 1, a web page could get past
   "confirm before send".
3. The HTTP routes showed no authentication either. Give all routes and the socket one shared rule.

## Why it feels like a demo, not a world
4. **The model does not steer behaviour.** `core/jepa_world.py:447` scores each action as hand-written
   utility minus 0.18 x model distance. The utility gaps dominate. With the shipped seed, removing the
   model changed 0 of 3,000 decisions; over five seeds, 0.8%. Run `python tools/agent/brain_gate.py`.
5. **The encoder is never trained** (`core/jepa_world.py:257`, a fixed random matrix). Only the predictor learns.
6. **There is little for it to learn.** The dynamics are fixed rules in the same file.
7. **Behaviour repeats.** In a 200-step run, the robot chose `greet_player` 182 times.
8. **Characters forget conversations.** `core/agent_hub.py:372` writes to `memory_log`, but the prompt
   at line 356 never reads it.
9. **The Unity brain is separate and simpler.** `OryonLocalJepaBrain.cs` takes "energy" from a sine wave
   (line 78) and picks "banter" from four fixed lines (line 140).
10. **No lip sync.** `JepaAgentVisual.cs:74` moves the whole body up and down while audio plays.
11. **No quest or story system** was found in `unity_src/Assets/Scripts`.
12. **Few character models.** The people and companions share about eight .glb model files.

## Reliability
13. **A clone cannot build the game.** `unity_src/` has code, not the Unity project's assets.
14. **Tests depend on one laptop.** Some hard-code `C:\Assistant`. There is no CI workflow.
    On Linux: 102 passed, 17 failed, and one file did not import. Many failures need Windows, the
    network or local assets, so the "199/200" figure could not be confirmed or refuted here.
15. **Asset licences are unknown** for many models in `ASSET_MANIFEST.md`. Check before you publish a build.
16. `.gitattributes` expects Git LFS, but four Blender files are committed as ordinary files.
    Two `.exe` files are committed too.
17. 29 `except Exception` blocks in the Python code do nothing but `pass` or `continue`, hiding failures.

## Looked fine
- No real API key was found by a pattern scan of files and history (only fake test values).
- Mail auto-send needs an allow-listed sender and category, and the shipped sender list is empty.

## README wording to correct
The README says the latent model is "driving" the citizens. Until `brain_gate.py` passes, this is
accurate: "Behaviour is rule-based. A small latent predictor learns online alongside it."
