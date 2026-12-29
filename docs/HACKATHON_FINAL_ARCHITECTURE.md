# ORYON — Living Virtual AI Simulation World (Final Submission Architecture)

## Overview
**ORYON** is a real-time bilingual (**English + Malayalam**) 3D open-world AI simulation where autonomous citizens, companions, and wildlife perceive their environment, predict outcomes with a **JEPA-inspired Latent World Model**, reason locally with **Ollama Gemma 4**, and speak aloud using **Sarvam AI Cloud** (`bulbul:v3` distinct speaker personas, Instant Voice Cloning, and `saaras:v4` STT).

> Note: **JEPA** (Joint-Embedding Predictive Architecture) is originally Yann LeCun's world-model framework. ORYON implements a compact, online-learning 16-D JEPA-inspired latent predictor running live behind all 14 world agents.

## Core Pillars
1. **JEPA-Inspired Multi-Agent World Model (`core/jepa_world.py`)**
   - 12-D state → 16-D normalized latent context encoder `z_t = tanh(W_e s_t + b_e)`.
   - Action-conditioned predictor `z_hat_{t+1} = tanh(W_p [z_t; e(a)] + b_p)` across 10 actions.
   - Online SGD minimizing prediction energy `||z_{t+1} - z_hat_{t+1}||^2`, persisting agent jobs, credits, tasks, moods, and memories (`data/jepa_world_state.json`).
2. **Local Gemma 4 Brain + Live Sarvam AI Voices (`core/agent_hub.py`)**
   - Local **Ollama `gemma4:e2b`** (`think: false`, ~`0.4s` warm inference) generates grounded in-character replies in strict Malayalam or English using live JEPA state.
   - **Sarvam AI Cloud (`bulbul:v3`)** gives every character a unique voice (`Raccoon` w/ owner clone fallback, `Robot`/`shubh`, `George`/`rahul`, `Leela`/`priya`, `Officer Stan`/`dev`, `Kuttan`/`gokul`, `Maya`/`neha`, `Meera`/`shreya`, etc.).
   - Unity downloads synthesized WAVs over `/api/agents/audio/{file}` and plays them from each character's **3D spatial `AudioSource`**.
3. **9 Connected Earth Worlds (Seamless Interstate Highway Loop)**
   - `Earth_Home ⇄ Earth_Puranadu ⇄ Earth_Camping ⇄ Earth_Meadow ⇄ Earth_MotelRoad ⇄ Earth_SnowPeak ⇄ Earth_CobaltCity ⇄ Earth_LastTide ⇄ Earth_BridgeBay ⇄ Earth_Home`
   - Drive straight through glowing **`HighwayPortalGate`** arches in **any vehicle** (Thunder, Crimson GT, **Herbie Beetle**, Sedan, Coupe) — preserves your vehicle and momentum into the next world!
   - **`Earth_CobaltCity`** now includes a **walkable sky-bridge ocean pier + enterable floating Citadel Command Deck** built from `BridgeBay_GLB` sci-fi hardware (`holo_table`, `cryo_core`, `wall_monitor_bank`, `control_chair`).
4. **Locomotion, Physics & Realism Fixes**
   - **`OryonWorldBounds.cs`**: Universal ground/water/canopy guard preventing Hero, Companions, NPCs, Animals & Cars from walking into oceans/ponds or climbing tree tops.
   - **`ThunderVehicleController.cs`**: Higher road speed (`32 m/s` base, `1.65×` boost), slope-normal pitch, elevated road surface raycast (`<= 4.5m`), and ALL former static `ShowCar_*` vehicles upgraded to drivable cars.
   - **Upgraded Rigged Raccoon (`Raccoon.glb`)**: Replaces the blocky cube mascot with a smooth sculpted, bandit-masked, 9-ring striped-tail rigged raccoon with `Idle`, `Walk`, and `Run` clips.
   - **Grounded `AnimalBrainAI.cs`**: Fixed static `_baseY` bug; rabbits/wildlife now align cleanly to terrain and steer back from water.

## Live Controls Inside Unity (`ORYON.exe`)
- `WASD` / Arrows: Walk or drive (Shift: Run / Boost, Space: Jump / Fly)
- `Enter`: Enter / Exit ANY car (including **Herbie Beetle**)
- `E`: Enter buildings, board **Cobalt Ocean Citadel**, or use interactive TV
- `G`: Talk directly to the nearest citizen, companion, or animal (**Gemma 4 + Sarvam AI voice**)
- `C` / `K`: Climb / Shake coconut palms
- `R` / `T` / `L` / `H` / `N`: Cycle Weather / Sky / Headlights / Horn / Mute
- `M`: Open World Map (quick-jump to any world)
- **Chat / Voice Bar** (English & Malayalam): `"walk"`, `"നടക്ക്"`, `"run"`, `"stop"`, `"drive herbie beetle"`, `"board cobalt"`, `"go to snow peak"`, `"പുറനാട് പോ"`, `"talk to george"`

## Quick Launch
Double-click `C:\Assistant\START_ORYON_WORLD.bat`!
