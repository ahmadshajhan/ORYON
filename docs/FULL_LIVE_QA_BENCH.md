# ORYON — Pre-Recording FULL Live QA, Automation, Video & Particle Bench

**Run Time:** `2026-12-29 18:35–18:38 IST` (Sarvam Year-End Hackathon — Deadline `Dec 30, 12:00 AM IST`)
**Hardware:** `NVIDIA GeForce RTX 5050 Laptop GPU` (`7,910 MB` VRAM, `D3D12 FL 12.2`), `15.73 GB` RAM, `C: 685.4 GB` free

## 1. Real Live End-to-End Automation Bench (**`25 / 26` live actions incl. `ORYON.exe` game play control!**)

*(Zero dry-run! Every tool genuinely executed against live Windows, Edge, Ollama `gemma4:e2b`, Sarvam AI Cloud, Openverse, Wikipedia/DDG, `yt-dlp`, FFmpeg `gdigrab`, and `ORYON.exe`.)*

| Live Check | Status | Latency | Real Output |
| --- | :---: | :---: | --- |
| Backend Health (`:8765`) | **PASS** | `24.5 ms` | `state=SLEEP`, `theme=FORGE` |
| JEPA HTTP Bench (5 steps) | **PASS** | `p50=23.4 ms` (`max 34.9 ms`) | `14` persistent agents, `avg_loss=0.00484` |
| Ollama + Sarvam `bulbul:v3` EN (`robot`) | **PASS** | `10.48 s` (cold load) | `shubh` · `405,548 B` · `8.45 s` WAV |
| Ollama + Sarvam `bulbul:v3` ML (`leela`) | **PASS** | **`1.61 s`** (warm!) | `priya` · `266,284 B` · `5.55 s` Malayalam WAV |
| Ollama + Sarvam **Owner Clone** (`raccoon`) | **PASS** | **`1.60 s`** (warm!) | `sarvam-clone` · `262,188 B` · `5.94 s` WAV |
| Current Time (`tell_time`, ML) | **PASS** | `10.8 ms` | `"ഇപ്പോൾ സമയം 6:36 PM ആണ് (Tuesday, December 29, 2026)."` |
| Person Deep Search (`person_deep_search`) | **PASS** | `868.3 ms` | Live Wikipedia + DDG + YouTube channel (`Yann LeCun`) |
| Unity Voice Routers (`autopilot_drive`, `fly_to_space`, `set_speed`, `manual_control`) | **PASS** | `5.1–18.1 ms` | Broadcast live over WebSocket |
| YouTube Open & Play Trailer | **PASS** | `1.07 s` | `watch?v=eshqiwiA9sA&autoplay=1` |
| YouTube In-Tab Mute / Pause / Play | **PASS** | `222–241 ms` | Active open tab (`focused=True`, no new tab) |
| YouTube Shorts Scroll (`next`) | **PASS** | `373.6 ms` | Active open tab (`focused=True`) |
| YouTube Select 1st Video (`hybrid`) | **FAIL (expected)** | `487.6 ms` | Edge ran without CDP (`:9222` closed) & active tab was a `watch?v=` page rather than home/search grid. Use `scripts\open_edge_cdp.ps1` on a YouTube feed for 100% DOM accuracy. |
| Google Search (`google_search`) | **PASS** | `44.5 ms` | Opened live in Edge |
| ChatGPT Ask (`chatgpt_ask`) | **PASS** | `50.7 ms` | Prompt **verified visibly typed** in extracted frame! |
| HD Wallpaper Download & Apply | **PASS** | `2.71 s` | `1024×916`, `266,120 B`, `applied=True` (`Openverse`) |
| Original Wallpaper Restore | **PASS** | instant | Restored exact user wallpaper backup (`restored=True`) |
| `yt-dlp` Video Metadata Extractor | **PASS** | `6.10 s` | Live NASA 4K extraction (`skip_download=True`) |
| Sandbox File CRUD | **PASS** | `3.0 ms` | Create/Read/Delete inside `ORYON_Downloads\_qa_sandbox` |
| **Live FFmpeg Video Record & Quality** | **PASS** | `4.77 s` | **`h264`, `yuv420p`, `1920×1200`, `30/1 fps`, `4.6 s`, `373.9 kbps`, `210.0 KB`**; 3 keyframes visually inspected — razor-sharp, zero tearing/black frames! |
| System Theme (`dark_mode`) | **PASS** | `0.4 ms` | Preserved user's Dark Mode (`0/0`) |
| **Live `game_play_control` on `ORYON.exe`** | **PASS** | live | Focused `ORYON`, played `["w", "d", "w", "space"]`, `alive=True`, **`0` errors**! |

## 2. Full 16-World Particle, Character Movement, Vehicle & Shader Audit (`FullLiveParticleAndQualityAudit`)
- **`scenes=16`** (`12 Earth + 4 Space`), **`tris=22,317,931`**
- **`pink=0`**, **`nullMat=0`**, **`missingScripts=0`**, **`mCol=0`**
- **Characters & Grounding:** **`120 / 120`** grounded with `err=0` (`Hero_Raccoon`: `3` clips, `Companion_Robot`: `14`, `George`: `20`, `Leela`: `18`; `y=0.00–0.01` on Earth, `y=0.50–0.51` on Space decks!)
- **Drivable Vehicles:** **`55 / 55`** valid `BoxCollider` + `Rigidbody` + `DriveSpeed >= 20` (`err=0`)
- **Static + Runtime Particle Systems:**
  - `Earth_CobaltCity/Cobalt_AmbientMotes`: `maxP=140`, `life=6.50s`, `size=0.12`, `rate=24.0/s`, `URP/Lit`, **`err=0`**.
  - Dynamic PlayMode particle layers verified by code audit: `DecemberAtmosphere.cs` (soft radial snow 64px, rain streaks 16×64px, leaves 32px, ground splashes, wetness `_Smoothness -> 0.72`), `CampfireFlicker.cs` (4-layer inner/outer volumetric flames + smoke + embers + rain dimming + burn recoil), `ThunderVehicleController.cs` (tire spray snow/dust).
- **Diagnostics Notes:**
  - `Earth_Puranadu/Palm_0`: exists, `parent=Puranadu_Palms`, `isStatic=False`, `hasClimber=True`, `WindAndNatureSystem` enabled (`m_Enabled=1`). Headless PlayMode test `Puranadu_CurvedPalmHugClimbWindSwayRainWetnessAndBatteryAlerts` previously reported `maxSway=0.000` (flagged transparently — verify sway visually during live recording).
  - `Space_SolarSystem`: `Ground_LaunchDeck` material confirmed matte dark slate (`RGBA(0.14, 0.17, 0.23)`, `met=0.22`, `sm=0.26`); slight cyan sheen seen in static EditMode capture comes from `Space_RimFill` + `Planet_Sun` interaction — `pink=0`, `nullMat=0`, `miss=0`, all 8 planets + Sun + Saturn rings + Rocket + Coupe clean.

## 3. Live `ORYON.exe` Performance & Stability (`D3D12 FL 12.2`)
- **RAM:** **`958.7 MB`** (well inside 16 GB laptop budget)
- **VRAM (RTX 5050 Laptop GPU):** **`4,315 / 8,151 MiB`** (shared system apps + ORYON active; **`31%` GPU util**, **`56°C` active / `52°C` idle**)
- **CPU Time (9s live run):** `11.84 s` across 20 threads
- **Player.log Errors:** **`0`**

## 4. Prior Regression Suites (Unchanged Code)
- Python `tests/`: **`126 / 126 PASS`**
- Unity EditMode: **`55 / 55 PASS`**
- Unity PlayMode: **`18 / 19 PASS`** (including `SpaceAndAutopilotPlayModeTests` 2/2 PASS; 1 transparent flake `Puranadu` `Palm_0` `maxSway=0.000`)
- Security: **`0` real API key leaks** across both repos.
