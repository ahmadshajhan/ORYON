# ORYON — Architecture Deep Dive

This document expands on the top-level diagram in [README.md](../README.md) with exact module boundaries, data flows, JEPA mathematics, Unity world topology, and safety planes.

![ORYON Reference System Architecture Blueprint](images/ORYON_Architecture_Diagram.svg)

*(Native vector `.svg` — open/import directly into Figma for editing, or view the 3300×2220 raster export at [ORYON_Architecture_Diagram.png](images/ORYON_Architecture_Diagram.png).)*

---

## 1. End-to-End Voice & Agent Turn Sequence

```mermaid
sequenceDiagram
    actor User as Ahmad (EN / ML / Manglish)
    participant Mic as AudioPipeline (16 kHz VAD)
    participant STT as Sarvam Saaras v4 (codemix)
    participant Core as FastAPI Core (:8765)
    participant JEPA as JEPA World Model (16-D)
    participant LLM as Ollama gemma4:e2b
    participant TTS as Sarvam Clone / Bulbul v3
    participant Win as Win32 / C++ / Gmail OAuth
    participant Unity as Unity 6 URP (16 Worlds)

    User->>Mic: Speaks command or presses G near citizen
    Mic->>STT: WAV buffer (auto-paused when no window open)
    STT-->>Core: Transcript + BCP-47 language code
    Core->>Core: Owner Voice-Print Verification
    alt Real PC Automation (YouTube, ChatGPT, Search, Wallpaper, Gmail, Record)
        Core->>Win: Execute safe tool (Tier-2 confirm for email/delete)
        Win-->>Core: Verified result JSON
        Core->>TTS: Synthesize spoken EN/ML confirmation
    else Unity World / Autopilot / Space Command
        Core-->>Unity: WebSocket world_interact payload
        Unity->>Unity: Move, Drive, AI Autopilot, or Rocket Ascent
    else Talk to AI Citizen
        Core->>JEPA: Step latent state & update prediction error E
        JEPA-->>Core: Mood, credits, action, memory, loss
        Core->>LLM: Grounded character prompt (think=false, ~0.43s)
        LLM-->>Core: 1-2 short spoken EN/ML sentences
        Core->>TTS: Synthesize persona WAV (Clone / Bulbul)
        TTS-->>Unity: Stream WAV -> 3D Spatial AudioSource
    end
```

---

## 2. Dual-Layer JEPA-Inspired Latent World Model

Explicitly inspired by **Yann LeCun's Joint-Embedding Predictive Architecture (JEPA)** — predicting compact latent dynamics rather than reconstructing pixels:

| Property | Python Civilization (`core/jepa_world.py`) | Unity On-Device (`OryonLocalJepaBrain.cs`) |
| :--- | :--- | :--- |
| State Input Dim | `12-D` (world, weather, time, energy, credits, proximity, social) | `6-D` real-time physical/proximity state |
| Latent Embedding Dim | `16-D` normalized vector | `8-D` normalized vector |
| Context Encoder | $z_t = \tanh(W_e s_t + b_e)$ | $z_t = \tanh(W_e s_t + b_e)$ |
| Action Predictor | $\hat{z}_{t+1} = \tanh(W_p [z_t; e(a)] + b_p)$ | $\hat{z}_{t+1} = \tanh(W_p [z_t; e(a)] + b_p)$ |
| Energy / Surprise | $E = \|z_{t+1} - \hat{z}_{t+1}\|^2$ | $E = \|z_{t+1} - \hat{z}_{t+1}\|^2$ |
| Candidate Actions | `10` (`walk_patrol`, `run_explore`, `greet_player`, `work_task`, `drive_world`, `enter_building`, `board_cobalt`, `graze_forage`, `flee_threat`, `rest_recharge`) | `6` (`patrol`, `work`, `socialize`, `explore`, `flee`, `rest`) |
| Adaptation | Online SGD updating $(W_p, b_p)$ | Real-time online update (works offline!) |
| Measured Performance | `2.06 ms/tick` · Loss `0.1224 -> 0.0054` (**`-95.6%`** over 200 ticks) · HTTP `p50=23.4 ms` | Continuous in-frame Unity simulation |

---

## 3. Complete 16-World Atlas (Unity 6 URP · `22.3M` Triangles)

### 12 Connected Earth Worlds (Interstate `HighwayPortalGate` Loop + Fog Blending)
| # | Scene | Biome / Highlights |
| :---: | :--- | :--- |
| 1 | `Earth_Home` | Cozy cabin village, enterable interior + interactive TV, wildlife, dusk/night lights |
| 2 | `Earth_Puranadu` | Kerala village, 10 curved climbable coconut palms, lake fish & lilypads, hut interior |
| 3 | `Earth_Camping` | Forest campsite, 4-layer volumetric campfire (smoke/embers/rain dim/burn recoil) |
| 4 | `Earth_Meadow` | Open garden meadow, pond, grazing patches, cottage |
| 5 | `Earth_MotelRoad` | Retro roadside highway, motel complex, diner, enterable rooms |
| 6 | `Earth_SnowPeak` | Alpine snow pass, frozen pond, dynamic snowfall, atmospheric mountain fog |
| 7 | `Earth_CobaltCity` | Coastal sci-fi city, cyan Sky-Bridge, enterable Ocean Citadel Command Deck |
| 8 | `Earth_LastTide` | Shipwreck cove, ocean shoreline, cabin, boids flock |
| 9 | `Earth_BridgeBay` | Transit bay hub, sci-fi bridge architecture, drivable fleet |
| 10 | `Earth_FantasticCity` | Dense stylized skyline district |
| 11 | `Earth_AbandonedCity` | Atmospheric night-street urban district |
| 12 | `Earth_FantasyVillage` | Timber village cabins & tropical palms |

### 4 Playable Space Worlds (`SpaceAndAutopilotPlayModeTests` Verified)
| # | Scene | Key Assets & Physics |
| :---: | :--- | :--- |
| 13 | `Space_SolarSystem` | Unlit blazing Sun + **8 NASA-textured orbiting planets** (incl. Saturn alpha rings) + `RocketShip.glb` + `FleetCar_Coupe.glb` |
| 14 | `Space_OrbitStation` | Modular `BabbageStation` (11 `.obj` parts, rotating rings) + `UpBase` outpost + giant rotating Earth globe below |
| 15 | `Space_Moon` | `MOON05.glb` crater horizon + glowing `EarthRise` + **low gravity (`-5.8f`)** + Lunar Beetle |
| 16 | `Space_Taris` | Alien metropolis planet (diffuse + night city-light emission) + `RocketShip.glb` + `FleetCar_Coupe.glb` |

---

## 4. Safety, Privacy & Manual Startup Architecture
- **No Unwanted Boot Overhead:** ORYON does **not** register Windows autostart entries — users launch manually via `START_ORYON_WORLD.bat` (starts Ollama if absent, live-mic FastAPI backend `:8765`, and fullscreen `ORYON.exe`).
- **Auto-Pause Microphone:** `AudioPipeline` pauses capture whenever no ORYON window (`ORYON.exe` or `http://127.0.0.1:8765`) is connected.
- **Owner Voice-Print Gate:** Speaker similarity check before executing voice actions.
- **Credentials & Confirmation:** Zero secrets committed to git; Google OAuth refresh token lives in Windows Credential Manager; email sends and file deletes require explicit Tier-2 confirmation; `Ctrl+Shift+X` triggers atomic native C++ abort.
