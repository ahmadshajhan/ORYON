# ORYON — A Living Virtual AI Civilization (Playable Prototype)

**ORYON** is a playable desktop prototype of a **living 3D virtual AI civilization** — a simulated open world where **autonomous AI agents perceive, predict outcomes via a JEPA-inspired Latent World Model, reason locally with Ollama Gemma 4, and speak aloud using distinct Sarvam AI voices (`Bulbul TTS` + Instant Voice Cloning + `Saaras v4` STT)**. Humans **hire, drive with, and collaborate with** AI citizens right inside the world: **Raccoon** (explorer), **ORYON Robot** (`shubh`), **George** (`rahul`), **Leela** (`priya`), **Officer Stan** (`dev`), **Kuttan** (`gokul`), **Maya** (`neha`), **Meera** (`shreya`), and wildlife — across **16 seamlessly connected Unity 6 URP Earth & Space worlds** (`12` Earth + `4` Space)!

### What Runs Live Today (Phase 14 — **16 Connected Earth & Space Worlds**, `199/200` Verified Tests!)
- **16 Connected Unity 6 URP Worlds (`ORYON.exe`, `2,435.3 MB`, `totalErrors=0`, `969.4 MB` smoke RAM, `PLAYER_LOG_ERRORS=0`):**
  - **12 Earth Worlds:** `Earth_Home`, `Earth_Puranadu`, `Earth_Camping`, `Earth_Meadow`, `Earth_MotelRoad`, `Earth_SnowPeak`, `Earth_CobaltCity`, `Earth_LastTide`, `Earth_BridgeBay`, `Earth_FantasticCity`, `Earth_AbandonedCity`, `Earth_FantasyVillage` (w/ continuous highway arches & horizon fog blending!)
  - **4 Playable Space Worlds (`pink=0`, `missingScripts=0`, `mCol=0`):** `Space_SolarSystem` (Sun + 8 NASA-textured orbiting planets + Saturn rings), `Space_OrbitStation` (`BabbageStation` + `UpBase` + rotating Earth below), `Space_Moon` (`MOON05.glb` crater horizon + `EarthRise` + low gravity `-5.8f` + Lunar Beetle), `Space_Taris` (alien metropolis planet w/ night city lights)
- **AI Highway Autopilot & Smooth Space Launch (`OryonAutopilotController.cs`):** Voice-commanded autonomous highway driving straight through `HighwayPortalGate` arches into the next Earth world, live speed scaling (`faster`/`slower`/`turbo`/`boost`), smooth Rocket/Plane ascent from Earth to Space (`>80m` verified!), and instant manual takeover (`WASD` / `"manual control"`).
- **Phase 14 Windows & Browser Voice Automations (`tools/power_actions.py`, EN + ML):** Current time (`tell_time`), live **FFmpeg `gdigrab` screen recording start/stop** (`ffprobe`-verified MP4), **YouTube Shorts scroll** (`Down`/`Up` arrow in active tab), **1st/2nd/Nth video selection**, movie trailer search/play, **person deep web search** (Wikipedia + DDG + YouTube channel), and safe Windows game play control (`game_play_control`).
- **JEPA-Inspired Multi-Agent World Model ([core/jepa_world.py](core/jepa_world.py) + Unity [OryonLocalJepaBrain.cs](C:/OryonUnity/Assets/Scripts/AI/OryonLocalJepaBrain.cs)):** Compact online-learning latent predictor (**16-D Python / 8-D C#** — inspired by Yann LeCun's Joint-Embedding Predictive Architecture) driving **14 persistent civilization profiles** (`2.06 ms/tick`, **95.6% prediction error drop** over 200 ticks: `0.1224 → 0.0054`) and **128+ `JepaAgentVisual` scene actors**.
- **Multi-Agent Local Gemma 4 + Sarvam AI Cloud Voices ([core/agent_hub.py](core/agent_hub.py)):** Press **`G`** near any character in Unity (or speak English/Malayalam) → local **Ollama `gemma4:e2b`** (`think: false`, sub-second warm inference) reasons from live JEPA mood/credits/world → **Sarvam AI `bulbul:v3` / Owner Voice Clone** synthesizes unique WAV speech played from that character's **3D spatial `AudioSource`**.
- **Phase 14 Test Bench Report:** [docs/TEST_BENCH_REPORT.md](docs/TEST_BENCH_REPORT.md) · **Full QA Report:** [docs/FULL_QA_REPORT.md](docs/FULL_QA_REPORT.md) · **Final Submission Kit:** [docs/FINAL_SUBMISSION_KIT.md](docs/FINAL_SUBMISSION_KIT.md)

### Verification & Architecture Reports
- **Pre-Recording Full Live QA Report (`25/26` live PC automations, FFmpeg 1080p check, RTX 5050 perf):** [docs/FULL_LIVE_QA_BENCH.md](docs/FULL_LIVE_QA_BENCH.md)
- **Phase 14 Test Bench Report (`199/200` PASS, 16 worlds, `2,435.3 MB` `ORYON.exe`):** [docs/TEST_BENCH_REPORT.md](docs/TEST_BENCH_REPORT.md)
- **Earlier Full Enterprise QA Scorecard:** [docs/FULL_QA_REPORT.md](docs/FULL_QA_REPORT.md)
- **Final Architecture Guide:** [docs/HACKATHON_FINAL_ARCHITECTURE.md](docs/HACKATHON_FINAL_ARCHITECTURE.md)
- **Final Hackathon Submission Kit & Demo Script:** [docs/FINAL_SUBMISSION_KIT.md](docs/FINAL_SUBMISSION_KIT.md)
- **Sarvam AI MCP setup:** [docs/SARVAM_MCP_SETUP.md](docs/SARVAM_MCP_SETUP.md)
- **Earlier verification matrix:** [TEST_REPORT.md](TEST_REPORT.md) · [BUGS.md](BUGS.md) · [D3D_ASSET_AUDIT.md](D3D_ASSET_AUDIT.md)

## Demo Videos & Hackathon Links
- **Final 1080p Director's Cut (5:32, Cold-Open + Full Walkthrough):** [ORYON — A Living Virtual AI Civilization (16 Earth & Space Worlds)](https://youtu.be/HgmUINbo6Ww)
- **Earlier 1080p Trailer (2:36):** [ORYON Sarvam Hackathon Trailer 1080p](https://youtu.be/yV4w_tcBew4)
- **16s Demo Clip (0:16):** [ORYON Sarvam Hackathon Demo 16s](https://youtu.be/ZfM3O4vH8ww)
- **Hackathon:** [Sarvam Year-End Hackathon](https://www.sarvam.ai/year-end-hackathon) (`#SarvamYearEndHackathon` · `@SarvamAI` · `@SarvamForDevs`)
- **Sarvam AI Platform & API Keys:** [sarvam.ai](https://www.sarvam.ai) · [Indus API Key Dashboard](https://indus.sarvam.ai/key-management)
- **Sarvam Developer Docs & Examples:** [docs.sarvam.ai](https://docs.sarvam.ai) · [Sarvam AI Cookbook](https://github.com/sarvamai/sarvam-ai-cookbook) · [Official `sarvam-mcp`](https://github.com/sarvamai/sarvam-mcp)
- **MCP Integration Guide:** [docs/SARVAM_MCP_SETUP.md](docs/SARVAM_MCP_SETUP.md)

---

## System Architecture & JEPA World Model

![ORYON Reference System Architecture Blueprint (Vector SVG — editable in Figma)](docs/images/ORYON_Architecture_Diagram.svg)

> **High-res PNG export:** [ORYON_Architecture_Diagram.png](docs/images/ORYON_Architecture_Diagram.png) · **Full Mermaid sequence diagram, JEPA equations & 16-world atlas:** [docs/ARCHITECTURE_DEEP_DIVE.md](docs/ARCHITECTURE_DEEP_DIVE.md)

```mermaid
flowchart LR
    U["User (Voice EN/ML/Manglish or Keyboard)"] --> M["Live Mic + Owner Voice Lock\n(Saaras v4 STT)"]
    M --> F["FastAPI Orchestrator (:8765)\ncore/app.py + core/agent_hub.py"]
    F --> J["JEPA-Inspired World Model\ncore/jepa_world.py (12-D -> 16-D)"]
    F --> G["Local Ollama gemma4:e2b\n(~0.43s warm, think=false)"]
    F --> S["Sarvam AI Cloud\n(Clone + Bulbul v3/v4-flash + Translate + LID + 105B)"]
    F --> A["Safe Desktop Automation\n(Win32/C++ DLL + YouTube + ChatGPT + Gmail OAuth)"]
    S --> W["Unity 6 URP Open World\n16 Worlds (12 Earth + 4 Space)"]
    J <--> W
    W --> C["3D Spatial AudioSource + 8-D C# JEPA\n+ Highway Autopilot + Rocket Launch"]
```

### JEPA-Inspired Latent World Model (No Pixel Reconstruction)
Explicitly inspired by **Yann LeCun's Joint-Embedding Predictive Architecture (JEPA)**, implemented in two synchronized layers:
- **Python Civilization Engine ([core/jepa_world.py](core/jepa_world.py)):**
  - **Context Encoder:** $z_t = \tanh(W_e s_t + b_e)$ maps each agent's `12-D` physical/social state to a compact `16-D` normalized latent representation.
  - **Action-Conditioned Predictor:** $\hat{z}_{t+1} = \tanh(W_p [z_t; e(a)] + b_p)$ forecasts future latent outcomes across **10 candidate actions** (`walk_patrol`, `run_explore`, `greet_player`, `work_task`, `drive_world`, `enter_building`, `board_cobalt`, `graze_forage`, `flee_threat`, `rest_recharge`).
  - **Online Adaptation:** surprise energy $E = \|z_{t+1} - \hat{z}_{t+1}\|^2$ updates predictor weights $(W_p, b_p)$ via online SGD as conditions change (`2.06 ms/tick`, loss **`0.1224 → 0.0054`**, **`-95.6%`** over 200 ticks; HTTP `/api/jepa/step` **`p50 = 23.4 ms`**).
- **On-Device Unity C# Engine ([OryonLocalJepaBrain.cs](unity_src/Assets/Scripts/AI/OryonLocalJepaBrain.cs)):** parallel `8-D` latent predictor running natively inside Unity even offline.

### Character-to-Sarvam-Voice Mapping
| Agent | Role | Sarvam AI Voice |
| :--- | :--- | :--- |
| **Raccoon** (`Hero`) | Explorer / Owner Avatar | **Instant Voice Clone** (`Ahmad-ORYON-EN/ML`, fallback `gokul`) |
| **ORYON Robot** | AI Systems Architect | `bulbul:v3` — `shubh` |
| **George** | Explorer / Driver | `bulbul:v3` — `rahul` |
| **Leela** | Malayalam Companion | `bulbul:v3` — `priya` |
| **Officer Stan** | City Patrol | `bulbul:v3` — `dev` |
| **Kuttan** (`puranadu_farmer`) | Kerala Village Host | `bulbul:v3` — `gokul` |
| **Ranger Kabir** (`camp_ranger`) | Forest Camp Guide | `bulbul:v3` — `amit` |
| **Ananya** (`meadow_host`) | Meadow Host | `bulbul:v3` — `kavya` |

### Final Verification Scorecard (`RTX 5050 Laptop GPU · D3D12 FL 12.2`)
| Metric | Result | Source Report |
| :--- | :---: | :--- |
| Connected Unity 6 Worlds | **16** (`12` Earth + `4` Space) | [TEST_BENCH_REPORT.md](docs/TEST_BENCH_REPORT.md) |
| Geometry / Shader / Script Audit | `22.3M` tris · **`0` pink** · **`0` missing scripts** · **`0` mCol** | [FULL_LIVE_QA_BENCH.md](docs/FULL_LIVE_QA_BENCH.md) |
| Grounded Characters / Vehicles | **`120 / 120`** chars · **`55 / 55`** cars (`err=0`) | [FULL_LIVE_QA_BENCH.md](docs/FULL_LIVE_QA_BENCH.md) |
| Automated Test Suites | **`199 / 200`** (`126` Py · `55` Edit · `18/19` Play*) | [TEST_BENCH_REPORT.md](docs/TEST_BENCH_REPORT.md) |
| Real Live Desktop Automations | **`25 / 26`** (YT, ChatGPT, Search, Wallpaper, FFmpeg MP4, Gmail OAuth) | [FULL_LIVE_QA_BENCH.md](docs/FULL_LIVE_QA_BENCH.md) |
| Standalone Player (`ORYON.exe`) | **`2,435.3 MB`** · **`958.7 MB` RAM** · **`0` Player.log errors** | [FULL_LIVE_QA_BENCH.md](docs/FULL_LIVE_QA_BENCH.md) |
| Security & Secrets | **`0` real API keys or passwords tracked on GitHub** | Deep `git grep` audit |

*\*Single flagged test: headless PlayMode `Puranadu` `Palm_0` wind-sway check reported `maxSway=0.000` in batchmode; CDP YouTube Nth click requires launching Edge via `scripts/open_edge_cdp.ps1`.*

## Sarvam AI Integration (Dual Cloud + Local Fallback)

ORYON genuinely integrates **6 Sarvam AI products** into live code while keeping the local offline voice stack (`IndicF5`, `Kokoro-82M`/`SAPI`, `IndicConformer`, `faster-whisper`) 100% intact:

| # | Sarvam Product | Model / Endpoint | Where Used in ORYON |
| :--- | :--- | :--- | :--- |
| 1 | **Instant Voice Cloning** | `POST /voices/create` & `POST /voices/clone` (`multipart/form-data`) | Speaks Malayalam & English in owner's cloned voice (`Ahmad-ORYON-ML` & `Ahmad-ORYON-EN`), disk-cached in `data/tts_cache/sarvam/` ([sarvam_client.py](tts/sarvam_client.py), [router.py](tts/router.py)) |
| 2 | **Bulbul TTS** | `bulbul:v4-flash` / `bulbul:v3` (`POST /text-to-speech`) | Sub-400 ms persona TTS fallback & selectable voice mode (`POST /api/sarvam/mode`) |
| 3 | **Saaras v4 STT** | `saaras:v4` (`POST /speech-to-text`, `mode="codemix"`) | Real-time Malayalam, English & **Manglish** voice transcription with automatic local `:8773` fallback ([capture.py](audio/capture.py)) |
| 4 | **Sarvam Translate / Mayura** | `sarvam-translate:v1` / `mayura:v1` (`POST /translate`) | **11 Indian languages** (`ml-IN`, `en-IN`, `hi-IN`, `ta-IN`, `te-IN`, `kn-IN`, `bn-IN`, `mr-IN`, `gu-IN`, `pa-IN`, `od-IN`) via `sarvam_translate` tool & `/api/sarvam/translate` |
| 5 | **Text-LID** | `POST /text-lid` | Script & BCP-47 language identification (`sarvam_detect_language` tool in [sarvam_tools.py](tools/sarvam_tools.py)) |
| 6 | **Sarvam 105B Conversations** | `sarvam-105b-conversations` (`POST /v1/chat/completions`) | Low-latency cloud conversational helper (`chat_sarvam()` in [sarvam_client.py](tts/sarvam_client.py)) |

### Live Round-Trip Benchmark (`TTS → Saaras v4 STT`)
Measured via `POST /api/sarvam/eval` (Beta Testers QA harness, saved to `data/sarvam_eval_report.json`):

| Engine | Avg TTS Latency | Avg STT (`saaras:v4`) | Avg Similarity | RTF |
| :--- | :---: | :---: | :---: | :---: |
| **Owner Voice Clone** (`POST /voices/clone`) | `841.1 ms` | `194.3 ms` | **`93.1%`** (`100%` EN · `98.2%` ML) | `0.278` |
| **`bulbul:v4-flash`** | **`386.9 ms`** | `163.3 ms` | **`95.1%`** (`98.4%` EN · `98.2%` ML) | **`0.143`** (~7× real time) |
| **`bulbul:v3`** (`gokul`/`shubh`) | `747.5 ms` | `166.4 ms` | **`95.4%`** | `0.232` |

### Setup Sarvam Cloud (`.env`)
Copy `.env.example` to `.env` (never commit `.env`!) and set your key from [indus.sarvam.ai/key-management](https://indus.sarvam.ai/key-management):
```env
SARVAM_API_KEY=your_key_here
ORYON_TTS_PROVIDER=sarvam
ORYON_STT_PROVIDER=sarvam
ORYON_SARVAM_TTS_MODEL=bulbul:v3
ORYON_SARVAM_STT_MODEL=saaras:v4
ORYON_SARVAM_USE_CLONE=true
```
Switch back to local offline engines anytime via `.env` (`ORYON_TTS_PROVIDER=local`, `ORYON_STT_PROVIDER=local`), voice command (`sarvam_voice_mode`), or `POST /api/sarvam/mode`. Run the automated **Beta Testers round-trip harness** (`Clone / Bulbul v4-flash / Bulbul v3 → Saaras v4 STT`) via `POST /api/sarvam/eval`.

See [docs/SARVAM_MCP_SETUP.md](docs/SARVAM_MCP_SETUP.md) for **`uvx sarvam-mcp`** client configuration.

### Connected Unity 6 URP 3D Open World (`C:\OryonUnity` + mirrored C# in `unity_src/`)
**16 connected playable Earth & Space worlds** (`22.3M` tris, `pink=0`, `nullMat=0`, `mCol=0`, `missingScripts=0`, **`55/55` EditMode + `18/19` PlayMode**, **`120/120` grounded characters**, **`55/55` drivable vehicles**, `ORYON.exe` **`2,435.3 MB`**, **`958.7 MB` live RAM** on RTX 5050):
- **12 Earth Worlds:** `Earth_Home`, `Earth_Puranadu`, `Earth_Camping`, `Earth_Meadow`, `Earth_MotelRoad`, `Earth_SnowPeak`, `Earth_CobaltCity` (Sky-Bridge + Ocean Citadel Command Deck), `Earth_LastTide`, `Earth_BridgeBay`, `Earth_FantasticCity`, `Earth_AbandonedCity`, `Earth_FantasyVillage`
- **4 Space Worlds:** `Space_SolarSystem` (Sun + 8 NASA-textured orbiting planets + Saturn rings), `Space_OrbitStation` (`BabbageStation` + `UpBase` + rotating Earth), `Space_Moon` (`MOON05.glb` crater horizon + `EarthRise` + low gravity `-5.8f`), `Space_Taris` (alien metropolis planet w/ night city lights)
- **One-Click Launch:** double-click **`START_ORYON_WORLD.bat`** (starts Live Mic Backend `:8765` + Fullscreen `ORYON.exe`).

---

## Requirements (Windows 11)
- Windows 11 laptop with dedicated NVIDIA GPU (tested on `RTX 5050 Laptop GPU`, `8 GB` VRAM, `16 GB` RAM)
- Microsoft Edge (pinned automatically to dGPU via `HKCU\Software\Microsoft\DirectX\UserGpuPreferences`)
- Python **3.12** venvs under `.venvs/` (`core`, `stt`, `tts-indicf5`) — note bare `python` on PATH may be 3.14, always invoke `.venvs\core\Scripts\python.exe`
- MinGW `g++` (only needed if rebuilding C++ DLLs — prebuilt static DLLs are included!)
- Local [Ollama](https://ollama.com/) with `gemma4:e2b` pulled
- Optional: 3D source library at `D:\3d` (`140` `.glb` files; `69` optimized assets are already under `hud/public/models/d3d/`)

---

## Quick Start & Packaging

### Run Directly
Double-click the **`ORYON`** Desktop shortcut (or run):
```powershell
powershell -ExecutionPolicy Bypass -File "C:\Assistant\scripts\run_oryon.ps1"
```
Boot progress & plain-English startup errors are logged to `C:\Assistant\data\startup.log`.

### Install from Package (`dist\ORYON-Windows-Setup.zip`)
1. Unzip `ORYON-Windows-Setup.zip` to a permanent folder (default `C:\Assistant`).
2. Run **`Install_ORYON.bat`** (or `scripts\install_oryon.ps1`).
   - Pins Edge / ORYON to the dedicated GPU (`GpuPreference=2;`)
   - Builds `native\oryon_world.dll` & `native\oryon_automate.dll` if missing
   - Creates **one** Desktop shortcut (`ORYON.lnk`) + Start Menu shortcut
   - Optionally enables Windows login autostart (`-EnableAutostart`)
3. Uninstall shortcuts & autostart anytime via **`scripts\uninstall_oryon.ps1`**.

### Rebuild C++ DLLs, HUD & Package
```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_cpp.ps1
cd hud && npm run build && cd ..
powershell -ExecutionPolicy Bypass -File scripts\package_windows.ps1
```

### Run Tests (Isolated DB + Dry-Run Safe)
```powershell
$env:ORYON_DB_PATH = "$env:TEMP\oryon_test.db"
$env:ORYON_AUTOMATION_DRY_RUN = "1"
$env:ORYON_ENABLE_MIC = "0"
.venvs\core\Scripts\python.exe -m pytest -q
```

---

## Supported Commands (Voice or Text Box)

You can speak naturally in **English, Manglish, or Malayalam** — or type directly into the bottom **`Ask ORYON (Malayalam / English)...`** text box. The **`HEARD` + `PLAN`** banner always shows what ORYON heard and every step before acting.

### 3D World & Character
- `go to space` / `take me to the sky` / `സ്പേസിലോട്ട് പോകാം` — rocket ascent to orbital station at `y = 140 m` above Earth
- `come down` / `return to earth` / `ഭൂമിയിലേക്ക് തിരിച്ച് വരൂ` — returns safely to village from any height
- `enter space station` / `observe the moon with telescope`
- `climb the coconut tree` / `drop coconuts` / `pick a coconut` / `തെങ്ങിൽ കയറി തേങ്ങ ഇടൂ`
- `walk to the windmill` / `touch the christmas tree` / `go to the barn` (works for any object in `worldLayout.ts`)
- `go fishing` / `sit on the chair` / `stand up` / `drive the car` / `dig` / `plant a tree`
- `put the axe back and stand still` / `open door` / `snow` / `rain` / `night mode` / `sunset mode` / `day mode`
- Multi-step: `go to the coconut tree, climb it and pick a coconut`

### Windows Desktop & Developer Control (C++ Win32 + UI Automation + `SendInput`)
- `open [any installed app]` — runtime `Get-StartApps` discovery (incl. Microsoft Store apps; honestly says if not installed)
- `open YouTube and play [query]` / `play the first video on YouTube` (skips Shorts, ads, `<60 s` clips)
- `search [topic] on Wikipedia` — resolves exact canonical article via OpenSearch
- `search [query]` — skips ads, opens best authoritative link with rationale
- `open VS Code, write this code print(42) and run it` / `create a folder called demo and open it in VS Code`
- `ask Copilot [question]` / `open Lenovo Vantage and run a scan`
- `install [app] from Microsoft Store` (requires confirmation before `winget install`)
- `check my GPU workload` / `battery status` / `what time is it` / `take a screenshot` / `volume up` / `volume down` / `mute`
- `send an email to ...` / `send a WhatsApp message to ...` (requires confirmation; see setup notes below)

### Languages & Identity
- `who made you` / `ആരാണ് നിന്നെ ഉണ്ടാക്കിയത്?` → Ahmad
- `speak in English` / `speak in Malayalam` / `auto language`

---

## Safety & Emergency Controls
- **`Ctrl+Shift+X`** (global hotkey) or saying **`stop` / `cancel` / `നിർത്തൂ`**: immediately halts speech, cancels active multi-step plans, and triggers the native C++ atomic abort flag (`oa_abort()`).
- **Mandatory confirmations** before sending emails/messages, overwriting files, or installing apps (`winget`/Store).
- **Dry-run mode:** set `ORYON_AUTOMATION_DRY_RUN=1` to test workflows safely without live cursor/keystrokes.
- **Audit log:** every automation action is recorded in `data\automation_audit.jsonl` with passwords/tokens redacted.
- **No UAC bypass:** admin prompts are never bypassed.

---

## Optional Setup Notes (Honest Blockers)
- **Gmail OAuth:** place Desktop OAuth credentials at `data\mail\client_secret.json` and run `.venvs\core\Scripts\python.exe core\cli.py mail auth`.
- **WhatsApp Desktop:** install from Microsoft Store if you want WhatsApp automation.
- **Local Offline Voice Stack:** Both `data\voices\user_ml.wav` and `data\voices\user_en.wav` are calibrated and kept intact alongside Sarvam Cloud cloning (switch via `ORYON_TTS_PROVIDER=local|sarvam`).
- **Skeletal Hero Rig (`B-15`):** `main_char.glb` (`pixellabs-glb-3347.glb`) is unrigged (`skins=0, anims=[]`). Rig it in Blender/Mixamo or switch to `george` / `leela` / `robot` (`skins=1`) for true finger/foot grip animation.
- **HUD Shortcuts:** `Ctrl+K` (Command Palette), `P` (Privacy Blur), `F` (Focus Mode), `G` (Hand Gestures), `Esc` (Stop).

---

## Copyright & License (All Rights Reserved)
**Copyright (c) 2026 Ahmad Shajahan. All Rights Reserved.**

Original ORYON source code, architecture, prompts, evaluation harness, and documentation are protected under a **proprietary All-Rights-Reserved license** ([LICENSE](LICENSE)):
- **NOT permitted without written permission:** copying, redistributing, modifying, re-uploading, commercial use, or submitting this project (or derivatives) as another party's work.
- **Permitted:** public viewing on GitHub and cloning/testing strictly by **Sarvam Year-End Hackathon judges and authorized reviewers**.
- **Authorship & Security:** see [CITATION.cff](CITATION.cff), [SECURITY.md](SECURITY.md), and [.github/CODEOWNERS](.github/CODEOWNERS).
- **Third-party software, APIs & assets** remain under their own licenses (see [NOTICE.md](NOTICE.md) and [docs/LICENSES.md](docs/LICENSES.md)). Personal voice samples and API credentials are excluded from this repository.
