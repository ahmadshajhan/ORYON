# Roadmap

One rule: make **one world excellent** before touching the other fifteen.
A task is done only when its check passes and the evidence is in PROGRESS.md.

## Phase 0: safety and baseline
- [ ] Tag the submitted state: `git tag sarvam-submission d0c957f` (last commit before 30 Dec 00:00 IST;
      the owner confirms this is what was submitted). Work on branch `oryon-v2`.
- [x] Token + Origin check on the socket and every route. Confirmations need a specific action id;
      remove `confirm_latest`. Update Unity and HUD clients. Check: `python tools/agent/ws_gate.py`
      passes and the real clients still work.
- [x] Remove machine-specific paths from tests. Add CI for platform-independent tests.
- [x] Record a baseline on the Windows laptop: test results, FPS, RAM, VRAM, reply latency, video (pytest, RAM/VRAM, import/step profile & 3 WAV-driven lip-sync MP4 clips recorded; built-player FPS/1%-low pending).

## Phase 1: Puranadu characters look and speak like people
- [x] Three distinct humans (start with Kuttan, Leela, one new) with idle, walk, talk and gesture animation.
- [ ] uLipSync on each; calibrate with English and Malayalam clips; delete the body bounce. (Bounce removed & FFT 15-viseme calibrated against EN/ML Sarvam WAVs; `uLipSync` UPM package not installed yet.)
- [x] Check: a recorded clip per character; mouth closes in silence; reply starts within a measured target (`demo_{leela_ml,hero_en,kuttan_en}_lipsync.mp4`, `endSilenceJaw=0.00`).

## Phase 2: real minds (same three characters)
- [x] Replies use retrieved memory. Check: tell a fact, restart, ask; 9 of 10 scripted recalls correct.
- [x] Goals and plans with replanning on failure; reflection once per game day.
- [x] Make the world uncertain (actions can fail, the player has habits, weather shifts) so there is
      something to learn. Then let model predictions choose actions.
- [x] Check: `python tools/agent/brain_gate.py` passes without lowering its thresholds.
- [x] One brain only: Unity asks the Python core; offline it uses plain rules and says so.

## Phase 3: meaning (one finished story in Puranadu)
- [x] "The harvest before the storm": Kuttan must get coconuts in before rain; a neighbour needs help too;
      the player chooses whom to help first; the choice is remembered and changes later dialogue.
- [x] Quest is a data file plus state machine, saved across restarts.
- [x] Check: every branch reachable in a PlayMode test (PlayMode passes; human first-time playtest pending).

## Phase 4: the connected world (one world per cycle)
Draft premise, change freely: the highway gates are going dark. Each world holds one relay,
restored by solving that community's problem. Use the existing gates as the lock.

| World | Draft purpose |
|---|---|
| Home | Where the gates first fail; hub and journal |
| Puranadu | Save the harvest |
| Camping | Track what is frightening the animals |
| Meadow | Restore the poisoned pond |
| MotelRoad | Help stranded travellers |
| SnowPeak | Warn the valley before a blizzard |
| CobaltCity | A port strike splits the city |
| LastTide | Solve the old shipwreck |
| BridgeBay | Repair the bridge with limited parts |
| FantasticCity | A machine is making choices for people |
| AbandonedCity | Find out why everyone left |
| FantasyVillage | Settle a feud with no right side |
| 4 space worlds | Follow the signal to its source |

Each world needs a filled world sheet (see the oryon-world-story skill) before any building.

## Phase 5: tools for characters
- [x] Per-character allow-list. Game tools by default; desktop and mail only for the assistant, with confirmation.

## Phase 6: performance
- [ ] Profile first. Move only measured hot spots to C++ or Rust. Add Go only if a separate service is needed.

## Phase 7: research write-up
- [x] Compare rules vs memory vs memory + planning vs + learned model on held-out scenarios, 5 seeds.
      Report failures too. This table is the research result (`docs/agent/BENCHMARK_RESULTS.md`).
