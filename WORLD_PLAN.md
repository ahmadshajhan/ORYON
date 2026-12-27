# ORYON — Connected Virtual Simulation World Plan (Unity URP + Python AI Backend)

- **Last updated:** 2026-12-27 (Phase 1)
- **Architecture:** **Unity LTS (URP, C#)** at `C:\OryonUnity` (local Git + Git LFS) connected over localhost HTTP/WebSocket to the existing **Python FastAPI AI / Voice / Gmail MCP / C++ UIA backend** in `C:\Assistant` (`:8765`, `:8771`, `:8773`, Ollama `gemma4:e2b`).
- **Why Hybrid Unity + Python Backend:** Preserves working Malayalam voice cloning (`IndicF5`), STT (`faster-whisper` + `IndicConformer`), 11-tool Gmail MCP, Playwright CDP + Vision + C++ `oryon_automate.dll`, while upgrading the 3D world to a real C# game engine with URP lighting, NavMesh AI, WheelColliders, additive scene streaming, and GTA-style map.
- **Hardware Envelope:** `i7-13650HX`, `15.73 GB RAM`, `RTX 5050 Laptop GPU` (`8 GB VRAM`). Target **`60 FPS`**, hard floor **`30 FPS`**, `1K/2K` runtime textures (8K originals kept untouched in `D:\3d`), additive scene loading + lightweight distant LOD proxies.

---

## 1. Earth World Map Layout (Fixed Coordinates, 1 Unit = 1 m, Additive Scenes)

Origin `(0, 0, 0)` is **Home**. All Earth places sit on one continuous coordinate plane connected by roads & flight corridors; Space lives in **separate additive scenes** with floating origin to prevent floating-point jitter.

| Place | Scene File | Approx Center `(X, Z)` | Footprint | Primary Assets | Vehicles / AI |
|---|---|---|---|---|---|
| **Home** *(Start)* | `Earth_Home.unity` | `(0, 0)` | `180 × 180 m` | Wooden Cottage Garden House + Nature Kit | **Thunder** (parked + flying), Raccoon, Robots |
| **Puranadu** *(Open House)* | `Earth_Puranadu.unity` | `(320, 40)` | `220 × 220 m` | Migrated ORYON snow village, palms, villa, lake | `Bumble`, Raccoon companions, snow |
| **Camping** | `Earth_Camping.unity` | `(-280, 260)` | `240 × 240 m` | `camping(1).rar` + `stylized_house_with_tent` | All robots accompany on "go camping" |
| **Meadow** | `Earth_Meadow.unity` | `(160, 320)` | `260 × 260 m` | `naturekit2` (+ missing-asset `SampleScene.unity` note) | Rabbits, `birdsS` flocks |
| **Lion Plains** | `Earth_LionPlains.unity` | `(-140, -340)` | `360 × 360 m` | `naturekit2` savannah | Rigged Lioness + Rabbits (NavMesh FSM) |
| **Highlands** | `Earth_Highlands.unity` | `(-540, -120)` | `500 × 500 m` | `landscape.blend` | Roads, `Titan` truck, `birdsS` |
| **Motel Road** | `Earth_MotelRoad.unity` | `(240, -380)` | `280 × 220 m` | `Cinematic-Motel-Environment` | `Blaze`, `Comet`, traffic cars (`CARS.zip`) |
| **Snow Peak / Greenridge** | `Earth_SnowPeak.unity` | `(-560, 560)` | `600 × 600 m` | `Snow+MountaIN.rar` + Greenridge (`Tree+1.glb`, confirmed sibling) | Snow, `E-45` airstrip |
| **Last Tide** | `Earth_LastTide.unity` | `(680, 440)` | `400 × 400 m` | `The Last Tide.glb` + `textures (1).zip` | `FantasyFox` villain zone + coast |
| **Port Rustiko** | `Earth_PortRustiko.unity` | `(640, -260)` | `380 × 380 m` | `puerto+rustiko.obj` + `tex.rar` | `Falcon`, street cars |
| **Cobalt City** | `Earth_CobaltCity.unity` | `(-60, 740)` | `460 × 460 m` | `cobalt_city.zip` + `fantastic_city_25_xyzdaily` | Traffic AI, `Iron-Stalker` |
| **Neon City** | `Earth_NeonCity.unity` | `(440, -760)` | `480 × 480 m` | `SciFy+Environment.blend` + `abandoned_horror_city` | `FantasyFox` + `Uv+Ready` monster fight zone |

## 2. Space Scenes (Separate Floating-Origin Group)

| Place | Scene File | Assets | Notes |
|---|---|---|---|
| **Launch Ascent (60s)** | `Space_Ascent.unity` | `arunangshubanerjee-rocket-ship-2090.glb`, `earth-00.glb`, `Free+Galaxies+8k.hdr` | Countdown → lift-off → clouds → sky black → Earth curves away → docking |
| **Enlanda Hub** | `Space_Enlanda.unity` | **Replacement needed:** `Enlanda_Project_Base.zip` is **Unreal Engine** (`.uproject/.uasset`); proposing `BridgeBay_GLB` + `Orbit Station` hub until UE export supplied | Main orbital hub + docking |
| **Orbit Station** | `Space_OrbitStation.unity` | `blend.zip` (`Space Station Scene.blend`) | Walkable interior + telescope |
| **Babbage Station** | `Space_Babbage.unity` | `BabbageStation.zip` | Satellite dock |
| **Up Base** | `Space_UpBase.unity` | `up_base.zip` | Orbital base |
| **Dark Chamber** | `Space_DarkChamber.unity` | `Dead+Space+chamber.obj` | Interior challenge room |
| **Solar System & Planets** | `Space_SolarSystem.unity` | `MOON05.glb`, `BlueMoon_AndyModel_v01.fbx`, **`Taris+(4k).zip`**, `Planets.blend`, custom **Black Hole shader** | Replaces `BlackHole.c4d` |
| **Spaceships** | Prefabs | `Voyager` (`3D+Models+and+Textures(1).rar` — checking via `7-Zip`), `Nova` (`DEtaile+SpaceShip.blend`) | Pilotable by raccoon/user |

## 3. Input Maps & Game Controls (§7)
Separate Unity **Input System** action maps (`Walk`, `Drive`, `Fly`, `Map`, `Menu`) active **only when Unity window is focused** (mouse released whenever ORYON runs desktop automation):
- `WASD` + Mouse: move/look · `Shift`: run · `Space`: jump / fly up · `Ctrl`: fly down · `Enter`: board/exit vehicle (companions board too) · `Right Click`: fight · `V`: camera toggle · `M`: GTA-style full map · `Esc`: pause/menu.
- Every action mirrored via WebSocket commands from `core/planner.py`.

## 4. Phase Gates (§13)
1. **Phase 1 (current):** Backup branch (`backup/pre-unity-phase1`), `7-Zip` + `Unity Hub`, `C:\OryonUnity` local Git LFS repo, `ASSET_MANIFEST.md`, `WORLD_PLAN.md`, Voyager RAR5 inspection.
2. **Phase 2:** Fix assistant bugs (`planner.py` `"a"` stripping bug, open-YouTube-window #1 click, `open Antigravity` direct `.exe`, `"go to <place>"` routing, test text box).
3. **Phase 3:** Unity **Home** scene, rigged Raccoon hero, Robot companions, `Walk/Drive/Fly/Map/Menu`, **Thunder** (`WheelCollider`).
4. **Phase 4:** One place at a time with screenshot + FPS + commit: Puranadu → Camping → Highlands → Motel Road → Snow Peak/Greenridge → Last Tide → Port Rustiko → Cobalt City → Neon City → Meadow → Lion Plains.
5. **Phase 5:** Vehicles, roadside parked + traffic AI, **Thunder flying mode** with high aerial world view.
6. **Phase 6:** Animals (`birdsS` flocking, rigged Lioness & Rabbit), Villain/Monster (`FantasyFox`, `Iron-Stalker`, `Uv+Ready`), right-click combat, NavMesh + FSM brains.
7. **Phase 7:** Space (60s rocket launch, Orbit/Babbage/Up Base/Bridge Bay/Dark Chamber/Solar System/Taris/Black Hole shader).
8. **Phase 8:** Full map (`M`), December snow settling, wind sway, LODs, occlusion culling, texture downscaling.
9. **Phase 9:** Full white-box/black-box/integration/interaction/voice (`≥90%` on 10 phrasings)/reboot/FPS tests + final `TEST_REPORT.md`.
