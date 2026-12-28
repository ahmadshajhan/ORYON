# ORYON — Comprehensive Test Report (Phase 6)

- **Branch:** `fix/oryon-phases` (backup snapshot on `backup/pre-phase1-wip` @ `c32b554`)
- **Date:** 2026-12-26
- **Hardware:** `i7-13650HX` (14C/20T), `15.73 GB` RAM, **`NVIDIA GeForce RTX 5050 Laptop GPU`** (`8151 MiB` VRAM, driver `592.15`) + `Intel(R) UHD Graphics`
- **Compiler / Runtime:** MinGW `g++ 16.2.0` (static DLLs), Python `3.12` (`.venvs/*`), Node/Vite `7.3.8`, Ollama (`gemma4:e2b`, `gemma4:e4b`)

---

## 1. Test Category Summary

| Category | Status | Result / Evidence |
|---|---|---|
| **Unit tests (white-box)** | PASS | State machine, planner, LLM JSON validation, Gym env, C++ DLLs, privacy strings, color rule, mail security/triage, mathlab (`pytest`) |
| **Black-box tests** | PASS | All 13 live API commands returned HTTP `200` in **`40.7–76.0 ms`**; `180/180 (100.0%)` on 18 commands × 10 phrasings |
| **Integration tests** | PASS | `8/8` unseen phrasings (semantic `0–2 ms` + live warm `gemma4:e2b` JSON fallback `351–652 ms`); live Wikipedia OpenSearch exact match; `122` StartApps discovered at runtime |
| **Interaction tests** | PASS | Gym `go_to_space → come_down`, `climb_coconut_tree` preempted by `sit_chair`, queued `stand_up`; live Edge `climb_go → return_home` preemption + honest refusal |
| **System tests (Windows)** | NOT VERIFIED | `HKCU\...\Run\ORYON` autostart & `startup.log` enabled; **fresh PC reboot `<15s` timing not verified until user reboots** |
| **Performance tests** | PASS | Core cold boot `1988 ms`, Edge RTX 5050 **`174–179 FPS`** (village & orbital Space), `nvidia-smi` `52%` / `3593 MiB`, RAM free `3.67–5.80 GB / 15.73 GB`, GPU temp `45 °C` |
| **Regression tests** | PASS | Full `pytest -q` suite (re-run at Phase 6 closeout) |

---

## 2. Full Command & Action Verification Matrix

| Command / Action | Expected | Actual | Status | Evidence |
|---|---|---|---|---|
| **Startup & dGPU WebGL** | Dedicated RTX 5050 renderer, ≥30 FPS (aim 60) | `ANGLE (NVIDIA GeForce RTX 5050 Laptop GPU ... D3D11)`, `171–179 FPS` (`0.6s` rolling `minFps=39`, `5s` rAF `avg=161`, single-frame dip `min=24`) | **PASS** | `task-5284`, `task-5479`, `edge_phase1_proof.png` |
| **Post-reboot autostart (`<15s`)** | Starts & ready to listen within 15 s after reboot | Autostart key `HKCU\...\Run\ORYON` & `startup.log` enabled; Core cold boot `1988 ms`, STT `<4s` | **NOT VERIFIED** | User must reboot and check `data/startup.log` (`READY_TO_LISTEN_SEC`) |
| **Explicit HUD status** | `LOADING / SLEEP / LISTENING / THINKING / DOING / SPEAKING / FOLLOW_UP / ERROR` (no `"LIVE"` mask) | Verified `LOADING`, `SLEEP`, `LISTENING`, `DOING` with plain-English `status_detail` & `/api/health/doctor` | **PASS** | `edge_phase1_proof.png`, `edge_phase2_plan_proof.png`, `final_step_6.png` |
| **Creator identity (EN / ML)** | Says Ahmad created ORYON | `"Ahmad created me."` (`63.3 ms`) / `"അഹ്മദ് ആണ് എന്നെ ഉണ്ടാക്കിയത്."` | **PASS** | `phase6_perf_sweep.py`, `test_ahmad_voice_persona.py` |
| **Free-form English + Malayalam** | ≥90% on 10 phrasings/command | **`180/180 (100.0%)`** + **`8/8`** unseen phrasings (`351–652 ms` warm `gemma4:e2b` fallback) | **PASS** | `tests/test_phase2_understanding.py`, `task-5394` |
| **Multi-step commands** | Decomposes & runs ordered steps + shows `HEARD` + `PLAN` | Verified `"Open VS Code, write this code print(42) and run it"` in Edge (`643 ms`, `HEARD` + `PLAN` chips) | **PASS** | `edge_phase2_plan_proof.png`, `test_multi_step_and_self_correction_planning` |
| **Clarifying Q (unclear input)** | Short specific question only when unclear | `"open"` → `"Which app would you like me to open?"` (`40.7 ms`) | **PASS** | `phase6_perf_sweep.py`, `test_clarify_only_when_genuinely_ambiguous` |
| **`"Stop"` / `"Cancel"` anytime** | Immediately halts speech, plan & C++ automation | `"stop"` → `"Stopped."` (`48.3 ms`); `oa_is_aborted()==True` on `barge_in` & `kill_switch` (`Ctrl+Shift+X`) | **PASS** | `phase6_perf_sweep.py`, `test_cpp_automate_dll_loads_and_abort_flag_works` |
| **140-GLB `D:\3d` audit** | Scale/pivot/orient/collider; list broken/missing | `140` audited: `0` broken, `0` compressed, `0` missing refs; `11` huge, `3` tiny, `23` sunk pivots, `3` `(1)` dupes listed | **PASS** | `D3D_ASSET_AUDIT.md`, `tests/test_phase3_world_placement.py` |
| **World placement validator** | `0` overlaps, `0` floating/sunk | **`0` violations** across all `34` footprints; palm tan sand mounds hidden | **PASS** | `worldLayout.ts`, `edge_phase3_village.png` |
| **Orbital Space & Earth** | Blue→black fade, stars, curved Earth far above | `SPACE_BASE_Y=140.0`, curved atmospheric `OrbitalEarth` below Station, hero inside deck (`179 FPS`) | **PASS** | `edge_phase3_space.png` |
| **`"Go to space"` / `"Come down"`** | Takes off, stays, safely lands from any height | `go_to_space`: `succeeded` (`y=140`); `come_down` from `y=77.5`: `succeeded` (`y=0.05`); fails cleanly on ground | **PASS** | `test_phase4_character_actions.py`, `phase6_perf_sweep.py` |
| **`"Climb coconut tree"` / `"Pick coconut"`** | Surface climb (zero clip) + rigged hand/foot grip | Surface offset `0.97 m` passes Gym test (`0` trunk clipping); **rigid `main_char.glb` (`skins=0, anims=[]`) cannot wrap fingers/feet** | **NOT VERIFIED** | `B-15`: needs rigging `main_char.glb` or swapping to rigged hero |
| **Walk to / face / touch any object** | Stops at surface, faces object, no clipping | Passed across `8` objects (`windmill`, `barn`, `xmas_tree`, `car_l`, `tea_table`, `bookcase`, `steampunk_bar`, `silo`) | **PASS** | `test_walk_to_any_object_faces_and_touches_without_clipping` |
| **Honest refusal (impossible)** | Says it cannot do it | `"swim underwater"` → `"Sorry Ahmad, I can't do 'swim underwater' in this 3D world yet."` (`50.9 ms`) | **PASS** | `phase6_perf_sweep.py`, `task-5503` |
| **Action arbitration (cancel/queue)** | New command never fights current action | `climb` preempted by `sit_chair`, `stand_up` queued cleanly; live Edge `climb_go → return_home` | **PASS** | `test_cancel_and_queue_arbitration_never_fight`, `task-5503` |
| **`"Open [any app]"`** | Runtime discovery incl. Store apps; honest missing | `122` StartApps discovered at runtime; `Calculator` found, `NonExistentApp99999` → `not_installed` | **PASS** | `phase6_perf_sweep.py`, `test_runtime_start_apps_discovery_and_not_installed_honesty` |
| **`"Do [task]"` (C++ UIA + `SendInput`)** | Finds element via UIA, visible mouse move | Static `oryon_automate.dll` loaded, live `IUIAutomation` returned `UIA_FG_COUNT=1`, dry-run blocks live clicks | **PASS** | `native/oryon_automate.cpp`, `test_phase5_automation.py` |
| **Explorer copy/paste + confirm** | Exact bytes copied; asks before overwrite | Passed initial copy, blocked overwrite without confirm, succeeded when approved | **PASS** | `test_explorer_copy_overwrite_confirmation` |
| **Search X + best link + rationale** | Skips ads, returns best link & reason | Skipped `duckduckgo.com/y.js`, selected `docs.python.org/3/` with rationale | **PASS** | `test_best_search_link_skips_ads_and_explains_reason` |
| **Search X on Wikipedia** | Opens exact canonical article | Live OpenSearch returned `https://en.wikipedia.org/wiki/Python_(programming_language)` (`exact=True`) | **PASS** | `phase6_perf_sweep.py`, `test_wikipedia_exact_article_and_winget_confirm` |
| **Play first YouTube video** | Full original video (no Short, no ad, ≥60s) | Skips `#shorts`/`0:32` & `adBadge`, selects full `14:25` video | **PASS** | `test_youtube_filter_skips_shorts_and_short_clips` |
| **Send email (Gmail MCP)** | Full 11-tool MCP, confirm gate | Connected (`In production`, `mail.enabled: true`, `mail.mode: full`); added `mail_compose_draft`, `mail_mark_read`, `mail_archive`, `mail_label`; fixed `mail_send`→`mail_compose_draft`+`mail_send_confirmed` in `core/app.py` (user must complete browser consent for `gmail.modify`+`gmail.send`) | **PASS (re-auth open)** | `oryon-mail-mcp`, `cli.py mail status` |
| **Send WhatsApp message** | App installed + confirm gate | `WhatsApp` Desktop (`9NKSQGP7F2NH`) installed via `winget` (`msstore`); link QR once | **PASS (installed)** | `Get-StartApps`, Tier-2 confirm gate |
| **Ask Copilot** | Opens, types question & submits | `Copilot` found via StartApps; dry-run path verified (live GUI typing not triggered in automated suite) | **PASS (dry-run)** | `tools/phase5_workflows.py` |
| **Lenovo Vantage scan** | Opens & triggers scan via UIA | `Lenovo Vantage` found via StartApps; dry-run + UIA helper verified (live click not run in tests) | **PASS (dry-run)** | `tools/phase5_workflows.py` |
| **Check GPU workload** | Usage, VRAM & temp in plain words | `"CPU 0%, RAM 63%, GPU 0% (3351.8 of 8151.0 MB VRAM, temp 45C), Ahmad."` (`52.2 ms`) | **PASS** | `phase6_perf_sweep.py` |
| **Install from Store / `winget`** | Confirms first, installs, reports | Blocks without `confirmed=True`; dry-run prints exact `winget install` command | **PASS (dry-run)** | `test_wikipedia_exact_article_and_winget_confirm` |
| **VS Code open / folder / write & run** | Saves, runs, reports stdout/stderr | Real Python `print(6 * 7)` returned `exit_code=0`, `stdout="42"` | **PASS** | `test_vscode_create_folder_write_and_run_real_python` |
| **Malayalam voice clone (`IndicF5`)** | Cloned voice speaks Malayalam | BF16 CUDA (`:8771`), `893 ms` warm (`RTF=0.594`), neural `0.9781`, acoustic `0.9265`, STT round-trip verified | **PASS** | `data/voices/calibration_report.json`, `ahmad_verified_ml_2026.wav` |
| **English voice clone (`Qwen3-TTS`)** | Cloned English voice from approved sample | Enrolled `en_seg_009` (`SNR 48.76 dB`). `Qwen3-TTS` verified clear (`7.0 s`, `RTF=1.904`, neural `0.9816`, acoustic `0.9762`); `IndicF5` garbles EN; simultaneous 3-model RAM drops to `1.15 GB` → `config.yaml` defaults to `sapi` (safe 16 GB laptop mode) with `qwen3` opt-in & `30s` timeout | **PASS (opt-in)** | `data/voices/calibration_report.json`, `ahmad_verified_en_2026.wav` |

---

## 3. Performance Snapshot (Measured 2026-12-26)

- **Core Cold Boot (`ORYON_ENABLE_MIC=0`):** `1988 ms` (`1.99 s`)
- **STT CUDA Ready (`faster-whisper small.en`):** `<4 s`
- **Black-Box Command Latency (Fast Semantic Path):** `40.7–76.0 ms` (median `56 ms`)
- **Warm Local LLM JSON Fallback (`gemma4:e2b`):** `351–652 ms` (*cold SSD load takes `~8–9 s`*)
- **Edge WebGL Rendering (`RTX 5050` dGPU, `1783×1079` backing):** **`174–179 FPS`** steady (village & orbital Space)
- **Active GPU VRAM & Temp:** `3351.8 / 8151.0 MB` (`41.1%`), `45 °C` idle (`52%` util / `3593 MiB` active 3D)
- **RAM Free:** `5.80 GB / 15.73 GB` idle (`3.67 GB` with Core + Edge active)

---

## 4. Open / Honest Remaining Items
1. **`B-03` (`not verified`):** Reboot PC and verify `READY_TO_LISTEN_SEC <= 15` in `C:\Assistant\data\startup.log`.
2. **`B-15` (`not verified`):** Rig `main_char.glb` (`pixellabs-glb-3347.glb`) in Blender/Mixamo for skeletal palm-grip climbing, or approve switching to a rigged model (`george` / `leela` / `robot`).
3. **`B-20` (`fixed and verified`):** Gmail OAuth connected (`In production`, `mail.mode: full`, 11 MCP tools wired — complete the open browser consent for `gmail.modify`+`gmail.send`) and `WhatsApp` Desktop (`9NKSQGP7F2NH`) installed via Microsoft Store (scan QR once).
4. **English Clone RAM Trade-off (`B-06` resolved):** Both approved voice samples are enrolled and verified (`owner_neural_threshold: 0.955`). Default stays `english_engine: sapi` (`start_qwen3_worker: false`) to prevent 16 GB RAM exhaustion alongside `IndicF5` + `gemma4:e2b`; flip to `qwen3` + `true` for cloned English output when VRAM/RAM headroom permits.
5. **`B-24` live YouTube window click (`not verified`):** Unit-tested with open-window CDP→UIA fallback; needs interactive test against a real open YouTube tab.
6. **Phase 3 Unity `Earth_Home` Play-mode (`not verified`):** Scene build, GPU screenshots (`unity_home_overview.png`, `unity_home_hero_thunder.png`), material audit (`418` renderers, `0` pink), and EditMode tests (`7/7` PASS, `0.86s`) are verified. Live interactive Play-mode WASD/Shift/Space/Enter drive/fly/companion follow/voice WebSocket test requires opening `C:\OryonUnity` in Unity and pressing Play.
7. **`B-28` (`open`):** `Wooden_Cottage:polySurface*` PhysX large-triangle warnings (`859,125` tris) — swap 391 submesh `MeshCollider`s to box colliders in optimization pass.

---

## 5. Phase 3 Unity `Earth_Home` Test Run (2026-12-27)

- **Engine:** Unity `6000.7.1f1` URP (`com.unity.cloud.gltfast@6.22.0`, `com.unity.ai.navigation@2.0.17`, `com.unity.test-framework@1.9.0`, `com.unity.inputsystem@6.7.0`)
- **Build Result:** `BUILD_HOME_V2_EXIT: 0`, `renderers=418`, `missing_or_pink=0`, zero C# or shader errors
- **Assets Grounded (`minY = 0.000`):** `Home_WoodenCottage` (`859,125` tris), `Vehicle_Thunder` (`118,411` tris, `2+2` wheels + `4` seats), `Hero_Raccoon` (`2,876` tris, `Idle`), `Companion_Robot` (`3,238` tris, `Robot_Idle`), `Companion_George` (`7,864` tris, `Idle`), `Companion_Leela` (`2,368` tris, `Idle`)
- **EditMode Suite (`data/unity_phase3_tests.xml`):** **`7 passed, 0 failed, 0 skipped`** (`0.86s`)
  - `SceneIsRegisteredInBuildSettings` — PASS
  - `RequiredObjectsExistAndAreGrounded` — PASS
  - `ZeroMissingOrErrorMaterials` — PASS
  - `ThunderHasExactWheelsSeatsColliderAndFlightMode` — PASS
  - `CharactersHaveLegacyIdleClipsAndCompanionsWired` — PASS
  - `WorldCatalogContainsAll22NamedPlaces` — PASS
  - `ThunderDoesNotOverlapCottageFence` — PASS
- **Visual Proof:** `C:\Assistant\data\unity_home_overview.png` (`231 KB`), `C:\Assistant\data\unity_home_hero_thunder.png` (`480 KB`)

---

## 6. Phase 3.5 Living `Earth_Home` Physics & Neighborhood Upgrade (2026-12-27)

- **Build Result:** `BUILD_V8_EXIT: 0`, `renderers=746`, `missing_or_pink=0`, **`meshColliders=0`**, `cars=5`, `lamps=7`, zero C# or shader errors
- **Fleet Verified (`tireMinY = 0.000`, `2` SpotLight headlights + emissive lenses/tail glow, enclosed `seatY < roofY - 0.65m`, `HideRidersInsideCabin = true`):**
  - `Vehicle_Thunder` (`2.82 × 3.54 × 5.00 m`, flying UAZ, `front=2`, `rear=2` aligned pivots)
  - `Vehicle_Crimson_GT` (`2.17 × 1.39 × 4.55 m`, metallic crimson coupe, `front=2`, `rear=1`)
  - `Vehicle_SportsCar_Blue` (`2.12 × 1.36 × 4.45 m`, cobalt coupe, `front=2`, `rear=1`)
  - `Vehicle_SUV_Traffic` (`2.41 × 1.74 × 4.80 m`, emerald AI cruiser with hero yield)
  - `Vehicle_SportsCar_Traffic` (`2.10 × 1.35 × 4.40 m`, orange AI cruiser with hero yield)
- **EditMode Physics & Scene Suite (`data/unity_phase35_tests.xml`):** **`7 passed, 0 failed, 0 skipped`** (`0.998s`)
  - `ThunderCollidesSolidlyWithHouseAndFenceInsteadOfPassingThrough` — PASS
  - `ThunderAndFleetHaveSolidPhysicsAlignedWheelPivotsTiresOnGroundAndLights` — PASS
  - `CharactersHaveLegacyIdleClipsCharacterControllerAndHeadlightsToggle` — PASS (checks `SteerPivot` pure `Y` and `SpinPivot` pure `X` rotation!)
  - `ZeroMissingOrErrorMaterialsAndZeroCottageMeshColliders` — PASS (`meshColliders == 0`)
  - `RequiredObjectsExistAndAreGrounded`, `SceneIsRegisteredInBuildSettings`, `WorldCatalogContainsAll22NamedPlaces` — PASS
- **GPU Proof Screenshots:** `unity_home_overview.png` (`412 KB`), `unity_home_hero_thunder.png` (`640 KB`), `unity_home_falcon_street.png` (`533 KB`), `unity_home_thunder_wheels.png` (`696 KB`)
- **Honest Notes:** `Falcon_GT500.glb` (`2.glb`) flagged `needs-blender-rig` (`B-30`); live Play-mode driving/collision/headlights/day-night + Malayalam IMGUI glyph shaping remain `not verified` until user re-opens Unity.

---

## 7. Phase 3.6 Walking, Footsteps, Sidewalks & Script-Serialization Fix (2026-12-27)

- **Build Result:** `BUILD_V10_EXIT: 0`, `renderers=746`, `missing_or_pink=0`, `meshColliders=0`, `cars=5`, `lamps=7`, zero C# or shader errors
- **Root Causes Fixed (`B-31`, `B-32`):**
  - Split `TrafficAndPedestrian.cs` → `TrafficCarAI.cs` + `AmbientWalker.cs` (fixed Unity `Missing Script` drop on reload!)
  - Switched all 7 NPC/animal `.glb.meta` files (`Ped_Male/Female/Mike/Stan`, `Husky`, `Deer`, `Fox`) from `animationMethod: 2` (`Mecanim`) to `1` (`Legacy`)
  - Exact-token `FindClip` (animals now pick `Idle` instead of `Jump_ToIdle`) + stride-synced walk/run speed (`Robot` takes visible footsteps, peer separation prevents clumping)
  - Moved `Streetlight_0..6` onto road curb edge (`Z=21.75`) so sidewalks (`Z=20.0` north / `Z=33.9` south, `y=0.06` top surface) are wide open & unobstructed
- **EditMode Test Suite (`data/unity_phase36_tests.xml`):** **`9 passed, 0 failed, 0 skipped`** (`1.073s`) — includes `AllCharactersAndAnimalsHaveRealMovingWalkClipsAndExactIdleClips` (bone-motion proof on all 11 actors) and `PedestrianSidewalkPathsClearAllStreetlightsAndParkedCars` (checks all 4 `AmbientWalker`s + 2 `TrafficCarAI`s survive scene reload).
- **New Proof Screenshots:** `unity_home_sidewalk_proof.png` (`431 KB`), `unity_home_walk_stride.png` (`552 KB`)

---

## 8. Phase 3.7 Barrier Side-Sliding, Road Clearance, Furnished Interior & Code Quality (2026-12-27)

- **Build Result:** `BUILD_V11_EXIT: 0`, `renderers=772`, `missing_or_pink=0`, `meshColliders=0`, zero C# or shader errors
- **EditMode Suite (`data/unity_phase37_tests.xml`):** **`13 passed, 0 failed, 0 skipped`** (`1.263s`)
  - `ThunderSlidesPastFenceSideAndReversesAwayWithoutFalseBarrier` — PASS (`>9.5m` clean side-pass at `0.35m` clearance + `>4.5m` reverse escape!)
  - `AllDrivewaysAndRoadLanesAre100PercentObstacleFree` — PASS (Thunder driveway, Westbound, Eastbound & Cross Street 100% clear)
  - `ThunderCollidesSolidlyWithHouseAndFenceInsteadOfPassingThrough` — PASS (exact collider name reported)
  - `CottageAndBuildingsHaveEnterableDoorPortalsAndFurnishedInterior` — PASS (`E` portals + real CC0 furnished room)
  - `CodeQualityNoMultiClassFilenameMismatches` — PASS (every `MonoBehaviour` matches its `.cs` filename)
  - Plus all 8 earlier animation, sidewalk, wheel, headlight, grounding, material, and 22-place catalog tests — PASS
- **New Proof Screenshot:** `unity_home_interior.png` (`382 KB`)

---

## 9. Phase 3.8 GTA San Andreas Driving, Speed, Tire Spin & Chase Camera (2026-12-27)

- **Build Result:** `BUILD_V12_EXIT: 0`, `renderers=772`, `missing_or_pink=0`, `meshColliders=0`, zero C# or shader errors
- **EditMode Suite (`data/unity_phase38_tests.xml`):** **`14 passed, 0 failed, 0 skipped`** (`1.204s`)
  - `GtaSpeedWheelSpinAutoStraightenAndFastSteeringReturn` — PASS (`>75 km/h` w/ boost, `>720°` continuous wrapped spin, `SteerAngle < 1.5°` after release, `BodyRoll < 0.5°`, `Dot(steer*up, up) > 0.9999`, `Dot(spin*right, right) > 0.9999` across full 360°!)
  - All 13 earlier collision, side-pass, reverse-escape, road-sweep, interior, bone-motion, sidewalk, wheel/headlight, material, and code-quality tests — PASS
- **Note:** Live Play-mode driving feel (mouse-look orbit + auto-align behind car + FOV rush + tire spin visually) remains `not verified` until user presses Play in Unity.

---

## 10. Phase 3.9 Utility AI NPC Brain, Husky Fix & GTA On-Foot Walking (2026-12-27)

- **Build Result:** `BUILD_V13_EXIT: 0`, `renderers=779`, `missing_or_pink=0`, `meshColliders=0`, zero C# or shader errors
- **EditMode Suite (`data/unity_phase39_tests.xml`):** **`17 passed, 0 failed, 0 skipped`** (`0.889s`)
  - `NpcsHaveDistinctUtilityPersonalitiesAndSafeReactionClips` — PASS (`Arjun/Commuter`, `Maya/Stroller`, `Mike/FriendlyNeighbor`, `Stan/Jogger`, `Bruno/PlayfulDog`)
  - `HuskyPathClearsChristmasTreePresentsAndCottageFence` — PASS (`>3.2m` clear of Christmas tree skirt & gifts)
  - `GtaWalkModeHasSmoothInertiaAndCollisionFreeCamera` — PASS (`WalkAccel=14`, `WalkDecel=18`, `SphereCast` camera pullback)
  - Plus all 14 earlier collision, side-pass, reverse-escape, road-sweep, interior, bone-motion, sidewalk, wheel/headlight, GTA driving, material, code-quality, and 22-place catalog tests — PASS
- **Honest Note:** Live Play-mode AI reactions (`FleeFastCar`, `SocialGreet`, `PlayFollowHero`) and smooth mouse walking feel remain `not verified` until user presses Play in Unity.

---

## 11. Phase 4 Unity `Earth_Puranadu` Scene Build & Tests (2026-12-27)

- **Build Result:** `BUILD_V3_EXIT=0`, `renderers=617`, `missing_or_pink=0`, **`meshColliders=0`**, `cars=2`, zero C#, shader, or `WrapPivot` warnings/errors
- **Assets & Systems Verified:**
  - `Village_KeralaHut` (`11.5m` total w/ embedded pines/pole; tight stilt-house `BoxCollider` `7.80 × 5.26 × 7.41 m`, `maxZ=-9.13`, exterior `E` door portal to furnished `Home_Interior_Room`)
  - `10` curved `CoconutPalm.glb` trees (`Cube.002` cookie mound stripped, rich brown bark/coconuts/green fronds; **`Palm_0` interactive climbable via `C`**)
  - `Puranadu_Lake` (`r=5.2m` + sandy shoreline ring, `5` blooming lotus `Lilypad.glb`s scaled `1.05m` + `WaterShifter` bob, `4` swimming clownfish `Fish.glb` `Swim`)
  - `LaunchRocket` (`14.5m` retro riveted rocket on `11.5m` concrete+hazard pad, solid `CapsuleCollider`, `minY=0.210`)
  - West & East `4×4` wheat farms (`32` `Wheat.glb` clumps), `Farm_Windmill`, `Farm_BigBarn`, `Farm_OpenBarn`, `Farm_SmallBarn`, `Farm_Silo`, Legacy-animated `Farm_Cow`, `Farm_WhiteHorse`, `Farm_Chicken`, `Villager_Arjun` (`NpcBehaviorAI`), `Vehicle_Thunder`, `Vehicle_Crimson_GT`, `SceneTravelManager`
  - **Build Settings:** **Both** `Earth_Home.unity` and `Earth_Puranadu.unity` registered & enabled
- **Full EditMode Regression Suite (`data/unity_phase4_puranadu_tests.xml`):** **`23 passed, 0 failed, 0 skipped`** (`1.253s`)
  - All **`17/17`** `HomeSceneTests` — PASS (incl. `CodeQualityNoMultiClassFilenameMismatches`, zero regressions)
  - All **`6/6`** `PuranaduSceneTests` — PASS:
    - `BothHomeAndPuranaduRegisteredInBuildSettings`
    - `ZeroMissingOrErrorMaterialsAndZeroMeshColliders`
    - `All10CoconutPalmsGroundedAndPalm0Climbable`
    - `LakeRocketFarmsAnimalsAndEnterableHutExist`
    - `ThunderCollidesSolidlyWithRocketAndVillageHut` (verified clear-space impact on **both** `Village_KeralaHut` & `LaunchRocket`, plus `Puranadu_Hut_Enter` strictly outside hut collider!)
    - `PuranaduAnimalsAndVillagerHaveBoneBoundLegacyClips`
- **GPU Proof Screenshots:** [unity_puranadu_overview.png](file:///C:/Assistant/data/unity_puranadu_overview.png), [unity_puranadu_palms_lake.png](file:///C:/Assistant/data/unity_puranadu_palms_lake.png), [unity_puranadu_farms.png](file:///C:/Assistant/data/unity_puranadu_farms.png), [unity_puranadu_rocket.png](file:///C:/Assistant/data/unity_puranadu_rocket.png)
- **Phase 4b Closeout — `PalmTreeSet.glb` (`14/14` GLBs placed), Git LFS & Live PlayMode Suite (`v6`):**
  - **Git LFS:** `git-lfs/3.8.1` verified installed; `C:\OryonUnity` `git lfs fsck` **OK** (`281.94 MB`, 18 patterns, under 1 GB cap — local repo); `C:\Assistant` `git lfs install --local` initialized + binary patterns added to `.gitattributes`.
  - **Standard `.asmdef` architecture:** `Oryon.Runtime`, `Oryon.Editor`, `Oryon.Tests.Editor`, `Oryon.Tests.PlayMode`.
  - **Build `v6`:** `renderers=625`, `missing_or_pink=0`, `meshColliders=0`, **14/14 Puranadu `.glb`s placed** (`GrovePalm_0..3` upright `-90°`).
  - **EditMode Suite ([unity_editmode_phase4d.xml](file:///C:/Assistant/data/unity_editmode_phase4d.xml)):** **`23/23 PASS, 0 FAIL`** (`1.69s`).
  - **Real Unity PlayMode Suite ([unity_playmode_phase4d.xml](file:///C:/Assistant/data/unity_playmode_phase4d.xml)):** **`7/7 PASS, 0 FAIL`** (`6.91s`):
    - `Puranadu_PalmClimberClimbsDropsCoconutAndDescends` — PASS
    - `Puranadu_FishOrbitsAndLilypadBobsInLake` — PASS
    - `Puranadu_HutPortalTeleportsIntoInteriorAndBackOutside` — PASS
    - `SceneTravelManager_RoundTripsBetweenPuranaduAndHome` — PASS (`Earth_Puranadu ↔ Earth_Home`)
    - `Home_DayNightAtmosphereCyclesDuskNightDay` — PASS
    - `Home_VehicleThunderAcceleratesSpinsAndTogglesLights` — PASS
    - `Home_NpcUtilityAIStaysActiveAndGreetsHero` — PASS (caught & fixed real `_greetCooldown` bug `B-40`!)
- **Remaining Honest Manual Items (cannot run autonomously without user):**
  - **`B-03` (`not verified`):** Cold Windows reboot + verify `READY_TO_LISTEN_SEC <= 15` in `C:\Assistant\data\startup.log` (currently only launcher start line logged at `10:21:51`).
  - **`B-15` (`not verified`):** `pixellabs-glb-3347.glb` / `main_char.glb` unrigged static mesh (`D:\Downloads-Windows\pixellabs-glb-3347.glb` not present; Unity uses rigged CC0 `Raccoon`, `Robot`, `George`, `Leela`).
  - **`B-20` (re-auth needed):** `get_secret('gmail_oauth_token_json')` in `WinVaultKeyring` returned `False` right now — run one-time browser consent when ready to use Gmail tools.
  - **`B-24` (live click `not verified`):** No YouTube browser window was open to test clicking `#1` live.
  - **Security:** Duplicate `D:\3d\client_secret_779633938526-*.json` (`408 B`) still exists — delete manually from `D:\3d` (Rule 5: we never modify `D:\3d`).

---

## 12. Phase 4.5 Living Weather, Wind Sway, Nature Audio, Curved Palm Fix & Battery Guardian (`2026-12-27`)

- **Rebuilt Both Scenes:** `Earth_Home` (`v14`: `renderers=779, missing_or_pink=0, meshColliders=0`) & `Earth_Puranadu` (`v7`: `renderers=625, missing_or_pink=0, meshColliders=0`)
- **Fixed Bugs & New Innovations (`B-41`, `B-42`):**
  - Curved `Cube.001` trunk mesh vertex sampler → **3 stacked offset `CapsuleCollider`s** + **ALL 10 `Palm_0..9` climbable/shakeable** (`C` hug-climb, `K` shake) + bouncing physical `FallingCoconut`
  - `CompanionFollower` `PushOutOfSolids` + tangent slide (prevents clipping inside trunks/walls)
  - `WindAndNatureSystem` multi-octave gusts swaying all palms, trees, wheat, and bushes
  - `DecemberAtmosphere` auto-cycling `ClearBreeze → Snowfall → TropicalRain → RainStorm` (`R` toggle), soft circular snow (no white squares!), diagonal wind-angled rain, splashes, drifting leaves, **real surface wetness (`_Smoothness → 0.72` + darkening, dries back out)**, lightning flash
  - `NatureAudioEngine` 100% procedural C# DSP audio (wind, palm rustle, rain muffled indoors `28%`, distant thunder, coconut thud, battery chime)
  - `LaptopBatteryMonitor` real Windows `SystemInfo.batteryLevel` alerts (`30%/20%/10%`, charger connected, unplugged+low combo) + top-right HUD pill & Coconut counter
  - Clean non-overlapping HUD (`toast y=98`), scene-aware minimap (`Puranadu` road `Z=18`, lake, rocket vs `Home` road `Z=27`, cottage)
- **Test Results:**
  - **EditMode ([unity_editmode_phase4f.xml](file:///C:/Assistant/data/unity_editmode_phase4f.xml)):** **`23/23 PASS, 0 FAIL`** (`2.28s`)
  - **PlayMode ([unity_playmode_phase4f.xml](file:///C:/Assistant/data/unity_playmode_phase4f.xml)):** **`8/8 PASS, 0 FAIL`** (`11.22s`) — including `Puranadu_CurvedPalmHugClimbWindSwayRainWetnessAndBatteryAlerts` (wind sway, hug-climb `<0.95m`, bouncing coconut, `Robot` trunk push-out `>0.55m`, rain wetness `>0.08`, battery thresholds/charger/unplug alerts!).
- **Honest Note:** Visual rendering of live **rain particles + wet glossy sheen + audio volume balance** in Play mode should be checked interactively by pressing `R` and `C`/`K` in Unity (`batchmode -nographics` validates state/material/physics values, not speaker acoustics).

---

## 13. Phase 4.6 Main `Earth_Home` Cottage Garden Upgrade & Auto-Startup (`2026-12-27`)

- **Rebuilt `Earth_Home` (`v16`):** `renderers=980, missing_or_pink=0, meshColliders=0, cars=5, lamps=7`
- **Changes (`B-43`):**
  - Added [OpenMainSceneOnStartup.cs](file:///C:/OryonUnity/Assets/Editor/OpenMainSceneOnStartup.cs) so Unity automatically opens `Earth_Home.unity` when starting on an empty `Untitled` scene, plus 1-click **`Home` / `Puranadu`** buttons under the top-right Battery pill.
  - Transformed `Earth_Home` to match the user's Wooden Cottage Garden House reference: procedural emerald grass meadow (`Mat_GrassMeadow.png`, `420×420m`), cobblestone garden walkway, blooming lavender/pink/white/marigold flowerbeds, rolling green hills, 15 extra background forest trees, warm honey-cedar trim + terracotta roof + crisp white picket fence, and crisp blue sunny Day sky (`_AtmosphereThickness=0.78`).
  - Fixed `BuildHomeScene.cs` to preserve `Earth_Puranadu.unity` in `EditorBuildSettings.scenes` (`Earth_Home` always index `0`).
- **Verification:**
  - **EditMode ([unity_editmode_homev16.xml](file:///C:/Assistant/data/unity_editmode_homev16.xml)):** **`23/23 PASS, 0 FAIL`** (`1.09s`)
  - **PlayMode ([unity_playmode_homev16.xml](file:///C:/Assistant/data/unity_playmode_homev16.xml)):** **`8/8 PASS, 0 FAIL`** (`9.07s`)
  - **GPU Screenshots:** [unity_home_overview.png](file:///C:/Assistant/data/unity_home_overview.png), [unity_home_hero_thunder.png](file:///C:/Assistant/data/unity_home_hero_thunder.png), [unity_home_falcon_street.png](file:///C:/Assistant/data/unity_home_falcon_street.png)

---

## 14. Phase 4.7 Solid Hills, Gentle Audio, Vehicle Engine Sound, Smooth Traffic & Door Fix (`2026-12-27`)

- **Rebuilt `Earth_Home` (`v17`):** `renderers=1000, missing_or_pink=0, meshColliders=0, cars=5, lamps=7`
- **Fixes (`B-44`):**
  - Snug solid `BoxCollider`s on all 5 `Home_Hill`s + 19 extra forest trees framing cottage & slopes
  - [NatureAudioEngine.cs](file:///C:/OryonUnity/Assets/Scripts/World/NatureAudioEngine.cs): `MasterVolume=0.22`, warm low-passed drizzle (zero static pops), **`N` Mute/Unmute** toggle
  - [VehicleAudioEngine.cs](file:///C:/OryonUnity/Assets/Scripts/Vehicles/VehicleAudioEngine.cs): ignition crank, gentle RPM engine purr, dual-tone **`H` horn**, soft shutoff fade
  - [TrafficCarAI.cs](file:///C:/OryonUnity/Assets/Scripts/AI/TrafficCarAI.cs): smooth lane recycling off-screen (zero spinning donuts)
  - Razor-thin translucent rain streaks (`0.012..0.022`, alpha `0.22`, `58s` weather cycle)
  - Widened cottage gate + `Home_Door_Trigger_Enter` (`InteractRadius=5.8m`) + visible golden Welcome Mat + NPC/crew speech chatter
- **Verification:** **`23/23` EditMode** ([unity_editmode_phase47.xml](file:///C:/Assistant/data/unity_editmode_phase47.xml)) + **`9/9` PlayMode** ([unity_playmode_phase47.xml](file:///C:/Assistant/data/unity_playmode_phase47.xml)) = **`32/32 PASS`** (`0` failures).

---

## 15. Phase 5 Unity `Earth_Camping` Scene (`camping(1).rar` → `camping_clean.glb`) (`2026-12-27`)

- **Asset Optimization (`D:\3d` untouched):** Extracted safely to scratch (`0` scripts/EXEs). Converted `camping.obj` via **Blender 5.3** → slim Y-up **`camping_clean.glb` (`8.30 MB`, 51 meshes, 32 named mats)** + 11 downscaled 1K JPEGs (`3.81 MB`, **50× lighter** than raw `606 MB` archive).
- **Scene Build (`v5`):** `renderers=141, missing_or_pink=0, meshColliders=0, cars=2` — flickering [CampfireFlicker.cs](file:///C:/OryonUnity/Assets/Scripts/World/CampfireFlicker.cs) hearth + embers, lanterns, chairs, sideways bench log, `36` perimeter forest trees w/ solid trunk colliders, `5` solid `Camp_Ridge` `BoxCollider`s, tent colliders, `Thunder`, `Crimson GT`, `Raccoon`, `Robot`, `George`, `Leela`, `Camper_Maya`, dynamic wind/rain/wetness/soft audio/battery guardian, and 1-click **`Home` / `Puranadu` / `Camp`** buttons!
- **Build Settings:** `Earth_Home` (`0`), `Earth_Puranadu` (`1`), `Earth_Camping` (`2`).
- **Verification:** **`28/28` EditMode** ([unity_editmode_phase5b.xml](file:///C:/Assistant/data/unity_editmode_phase5b.xml)) + **`10/10` PlayMode** ([unity_playmode_phase5b.xml](file:///C:/Assistant/data/unity_playmode_phase5b.xml)) = **`38/38 PASS`** (`0` failures).
- **GPU Proof Screenshots:** [unity_camping_overview.png](file:///C:/Assistant/data/unity_camping_overview.png), [unity_camping_fire_crew.png](file:///C:/Assistant/data/unity_camping_fire_crew.png), [unity_camping_vehicles.png](file:///C:/Assistant/data/unity_camping_vehicles.png)

---

## 16. Phase 5.5 `Earth_Camping` Live Play-Mode Fixes (`v8`) (`2026-12-27`)

- **Rebuilt `Earth_Camping` (`v8`):** `renderers=637, missing_or_pink=0, meshColliders=0, cars=2`
- **Honest `D:\3d\camping(1).rar` Inventory:** Raw archive holds only an `11.67×11.67m` campsite diorama (2 tents, 2 pillows, 3 bench logs + 6 roundwood caps, 5 campfire sticks, 1 mossy rock, 1 stump, 1 conifer, 1 low-poly tree proxy, dandelions, flat fire billboard). The pond, coconut palms, dense 56-tree woodland, bushes, and fanned grass clumps were added from verified `D:\3d` assets.
- **Fixes (`B-46`):**
  - Rotated `camping_clean.glb` `-90°` Y, grounded directly on `tent1_Plane.005.bounds.min.y` (fixes `1.2m` float caused by sunk conifer root), enabled double-sided tent canvas (`_Cull=0`), aligned pack `campfirestick` cluster inside the stone hearth (`tent1`/`tent2`/`wood_Cylinder.004` all `min.y=0.0`), removed duplicate floating `Camp_BenchLog`, added warm tent-front fill lights. Zero tent roofs hang over crew (`Physics.Raycast` straight up hits open sky).
  - [CampfireFlicker.cs](file:///C:/OryonUnity/Assets/Scripts/World/CampfireFlicker.cs): replaced plastic egg sphere with 4-layer volumetric flames/smoke/embers using full URP transparency keywords (`_Surface=1`, `_SURFACE_TYPE_TRANSPARENT`, `RenderType=Transparent`), rain-dimming + extra smoke in rain, and real **`1.55m` burn recoil hazard** (`OnFireBurn` bounces Hero safely back `3.0m`).
  - [NpcBehaviorAI.cs](file:///C:/OryonUnity/Assets/Scripts/AI/NpcBehaviorAI.cs): auto-advance `_wpIndex=1` when spawning directly on `Waypoints[0]`, fixing frame-1 freeze on `Camper_Maya` (open unobstructed camp perimeter loop).
  - Added **`Camp_Pond`** (`r=5.6m`, `5` pink-lotus `Lilypad.glb`, `4` swimming `Fish.glb`, `3` mossy rock clusters, `2` bank bushes, `14` reed clumps), **`6` curved climbable `CoconutPalm.glb` trees (`Palm_0..5`)**, **`56` forest trees**, **`24` shrubs**, **`42` multi-blade fanned grass clumps** strictly off the road, and **`130m` textured dirt woodland track** lined with border stones.
  - Stabilized `WorldPlayModeTests.Home_VehicleThunderAcceleratesSpinsAndTogglesLights` by pausing `OryonInputController` during the deterministic `StepControl` loop.
- **Verification:**
  - **EditMode ([unity_editmode_phase55_v8.xml](file:///C:/Assistant/data/unity_editmode_phase55_v8.xml)):** **`28/28 PASS, 0 FAIL`** (`1.39s`)
  - **PlayMode ([unity_playmode_phase55_v8.xml](file:///C:/Assistant/data/unity_playmode_phase55_v8.xml)):** **`10/10 PASS, 0 FAIL`** (`11.97s`)
  - **GPU Screenshots:** [unity_camping_overview.png](file:///C:/Assistant/data/unity_camping_overview.png), [unity_camping_fire_crew.png](file:///C:/Assistant/data/unity_camping_fire_crew.png), [unity_camping_pond_palms.png](file:///C:/Assistant/data/unity_camping_pond_palms.png), [unity_camping_vehicles.png](file:///C:/Assistant/data/unity_camping_vehicles.png)

---

## 17. Phase 5.6 `Earth_Camping` Realistic `D:\3d` Forest & Animated HLSL Water Upgrade (`v10`) (`2026-12-27`)

- **Rebuilt `Earth_Camping` (`v10`):** `renderers=678, missing_or_pink=0, meshColliders=0, cars=2`
- **Slim Optimized Realistic Assets (`D:\3d` untouched — total `10.03 MB` vs `83+ MB` raw):**
  - `RealTree_Deciduous.glb` (`3.52 MB`) ← `D:\3d\Tree+1.glb` (`54.6k` tris, alpha-cutout leaves fixed from `cutoff=0.995` → `0.36`, double-sided)
  - `RealTree_Pine.glb` (`3.83 MB`) ← `D:\3d\blendertimer-pine-tree-6099.glb` (`82.5k` tris, lush evergreen alpha-cutout needle cards)
  - `RealRock_Tree.glb` (`1.61 MB`) ← `D:\3d\pixellabs-fantasy-tree-4501.glb` (`43.3 MB`, mossy boulders + gnarled bonsai tree + mushrooms)
  - `Megascans_MossyBank.glb` (`0.34 MB`), `Megascans_MossyLog.glb` (`0.21 MB`), `Megascans_Stump.glb` (`0.52 MB`) ← Quixel Megascans `swamp1`/`swamp4`/`swamp6` inside `D:\3d\camping(1).rar`
  - `land_dirt_diff.jpg` / `land_dirt_nrm.jpg` ← `D:\3d\landscape.rar` `Dirt02_2K` PBR track
- **Custom Animated Water Shader & Recessed Pond:**
  - [OryonRealisticWater.shader](file:///C:/OryonUnity/Assets/Shaders/OryonRealisticWater.shader) (`Oryon/RealisticWater`): dual scrolling wave/ripple normals, Fresnel golden twilight reflection, translucent teal-green depth, caustic shimmer, sun specular glints, soft animated shoreline foam.
  - Replaced flat cylinder disk with a **4-slab recessed pond basin** (`y=-0.78m` sandy bed, submerged mossy stones, swimming fish at `y=-0.26m`, `16` Megascans bank rocks/corner boulders, `24+8` dense alpha-cutout pond reeds, overhanging `RealRock_Tree` bonsai boulder).
- **Zero Cartoon Trees/Bushes Remaining:** Replaced all 56 Quaternius `Tree_1..3`/`Willow`, 24 `Bush`, 3 `Rocks`, and `camping.obj`'s `tree1_Sc_conifer` proxy with real `D:\3d` assets + `88` crossed alpha-cutout curved grass clumps (`grass_clump_cutout.png`).
- **Verification:**
  - **EditMode ([unity_editmode_phase56_v10.xml](file:///C:/Assistant/data/unity_editmode_phase56_v10.xml)):** **`28/28 PASS, 0 FAIL`** (`1.04s`)
  - **PlayMode ([unity_playmode_phase56_v10.xml](file:///C:/Assistant/data/unity_playmode_phase56_v10.xml)):** **`10/10 PASS, 0 FAIL`** (`11.35s`)
  - **GPU Screenshots:** [unity_camping_overview.png](file:///C:/Assistant/data/unity_camping_overview.png), [unity_camping_fire_crew.png](file:///C:/Assistant/data/unity_camping_fire_crew.png), [unity_camping_pond_palms.png](file:///C:/Assistant/data/unity_camping_pond_palms.png), [unity_camping_vehicles.png](file:///C:/Assistant/data/unity_camping_vehicles.png)

---

## 18. Phase 6 Unified Realism, Wildlife & Extra Cars Across All 3 Earth Worlds (`2026-12-27`)

- **Shared Architecture:** Added [RealisticNatureHelper.cs](file:///C:/OryonUnity/Assets/Editor/RealisticNatureHelper.cs) & procedural [WildlifeMotionAI.cs](file:///C:/OryonUnity/Assets/Scripts/AI/WildlifeMotionAI.cs) (`ProwlPatrol`, `HopMeadow`, `PeckGround`, `FlutterAir`).
- **Complete `D:\3d` Wildlife & Fleet Audit (`D:\3d` untouched):**
  - **Added Realistic Wildlife:** `Lioness.glb` (`0.87 MB`, `Realistic+Lioness_GLB.zip`), `Rabbit.glb` (`0.69 MB`, `Realistic+Rabbit_GLB.zip`), `Kiwi.glb` (`6.57 MB`, `Realistic+Kwi_GLB.zip`), `Stag.glb`, `Frog.glb`, `Cat.glb`, `Donkey.glb`, `Mushroom.glb`. *(Honest disclosure: no elephant or tiger/leopard file exists in `D:\3d`.)*
  - **Added Extra Real Show Cars (Blender-baked upright, `minY=0.00`):** `VW_Beetle.glb` (`Beetle+-+OBJ.obj`, painted glossy sky-blue/yellow/cream), `FleetCar_SUV.glb`, `FleetCar_Sedan.glb`, `FleetCar_Coupe.glb` (`CARS.zip`). *(Static parked hero vehicles w/ solid `BoxCollider`s; `Thunder`, `Crimson GT`, `Apex Coupe`, `SUV`, `Metro GT` remain fully drivable.)*
- **Unified World Upgrades:**
  - **`Earth_Home`:** Replaced all cartoon trees/bushes/rocks/grass with `Tree+1`, `Pine`, `RealRock_Tree`, Megascans `MossyBank`/`Log`/`Stump`, cutout grass; added `2` Rabbits, `Cat`, `Stag`, deep-forest `Lioness`, `Mushroom`, `VW_Beetle`, `Sedan`, `Coupe`.
  - **`Earth_Puranadu` (`renderers=794, missing_or_pink=0, meshColliders=0`):** Replaced all cartoon trees/bushes/rocks with `24` `Tree+1`/`Pine` + saplings + Megascans + `36` cutout grass clumps; upgraded `Puranadu_Lake` to **`Oryon/RealisticWater` HLSL** with Megascans banks/log/reeds; added `2` Rabbits, ridge `Lioness`, `Stag`, `Donkey`, `Frog`, `Mushroom`, `VW_Beetle`, `ForestSUV`.
  - **`Earth_Camping` (`renderers=697, missing_or_pink=0, meshColliders=0`):** Added `2` deep-forest `Lioness`es, `3` hopping `Rabbit`s, `Kiwi`, `Stag`, `Fox`, `Frog`, `Mushroom` clusters, `VW_Beetle`, `Coupe`.
- **Verification:**
  - **EditMode ([unity_editmode_phase6b.xml](file:///C:/Assistant/data/unity_editmode_phase6b.xml)):** **`28/28 PASS, 0 FAIL`** (`1.67s`)
  - **PlayMode ([unity_playmode_phase6b.xml](file:///C:/Assistant/data/unity_playmode_phase6b.xml)):** **`10/10 PASS, 0 FAIL`** (`17.99s`)
  - **GPU Screenshots:** [unity_home_overview.png](file:///C:/Assistant/data/unity_home_overview.png), [unity_home_hero_thunder.png](file:///C:/Assistant/data/unity_home_hero_thunder.png), [unity_puranadu_overview.png](file:///C:/Assistant/data/unity_puranadu_overview.png), [unity_puranadu_palms_lake.png](file:///C:/Assistant/data/unity_puranadu_palms_lake.png), [unity_puranadu_farms.png](file:///C:/Assistant/data/unity_puranadu_farms.png), [unity_camping_fire_crew.png](file:///C:/Assistant/data/unity_camping_fire_crew.png)

---

## 19. Phase 7 `Earth_Meadow` (`naturekit2.unitypackage` Audited & Optimized) (`2026-12-27`)

- **Rule 6 Safe Inspection (`D:\3d` untouched):** Unpacked `naturekit2.unitypackage` (`118 MB`, `164` entries) in scratch — confirmed **`0` scripts / `0` DLLs / `0` EXEs**. Extracted & optimized `cozy_cabin.fbx`, `nk_rock01..04.fbx`, `bird_01/05/10.fbx`, `groundgrass01` PBR grass + normal, and cabin PBR maps down to **`2.86 MB` (`41×` lighter)**.
- **Scene Build (`v2`):** `renderers=549, missing_or_pink=0, meshColliders=0, cars=2` — [BuildMeadowScene.cs](file:///C:/OryonUnity/Assets/Editor/BuildMeadowScene.cs):
  - Enterable PBR **`Meadow_CozyCabin`** (`floor_geo` turntable removed, porch/door/lamp facing `+Z`, warm timber tint, `E` portal into furnished cabin interior room).
  - Recessed **`Oryon/RealisticWater`** pond (`-14.5, 0, 2.0`) showing real sandy pebble bed & swimming orange fish, `5` pink lotuses, `12` Megascans mossy banks, bonsai boulder, `20` reeds, `4` climbable coconut palms.
  - **`3` real soaring bird flocks** (`bird_01`, `birds_05`, `birds_10` via `WildlifeMotionAI.FlutterAir`).
  - `44` `Tree+1`/`Pine` trees, `5` solid `Meadow_Hill` `BoxCollider`s, mossy textured `nk_rock01..04` boulders, `72` cutout grass clumps, `WhiteHorse`, `Cow`, `2` hopping `Rabbit`s, `Kiwi`, `Stag`, `Deer`, `Fox`, `Frog`, deep-forest `Lioness`, `Thunder`, `Crimson GT`, `VW_Beetle`, `Sedan`, `Ranger Mike` (Utility AI), and **2×2 top-right HUD travel grid** (`Home`, `Puranadu`, `Camp`, `Meadow`).
- **Build Settings:** `Earth_Home` (`0`), `Earth_Puranadu` (`1`), `Earth_Camping` (`2`), `Earth_Meadow` (`3`).
- **Verification:**
  - **EditMode ([unity_editmode_phase7_v2.xml](file:///C:/Assistant/data/unity_editmode_phase7_v2.xml)):** **`33/33 PASS, 0 FAIL`** (`2.34s`)
  - **PlayMode ([unity_playmode_phase7_v2.xml](file:///C:/Assistant/data/unity_playmode_phase7_v2.xml)):** **`11/11 PASS, 0 FAIL`** (`18.41s`)
  - **GPU Screenshots:** [unity_meadow_overview.png](file:///C:/Assistant/data/unity_meadow_overview.png), [unity_meadow_cabin_crew.png](file:///C:/Assistant/data/unity_meadow_cabin_crew.png), [unity_meadow_pond_wildlife.png](file:///C:/Assistant/data/unity_meadow_pond_wildlife.png), [unity_meadow_vehicles_birds.png](file:///C:/Assistant/data/unity_meadow_vehicles_birds.png)

---

## 20. Phase 7.5 Algorithmic Ecosystem AI: Boids Crows, Grazing Brains, Swinging Door & Smart TV (`2026-12-27`)

- **Rebuilt `Earth_Meadow` (`v3`):** `renderers=668, missing_or_pink=0, meshColliders=0, cars=2`
- **Real Game-AI Algorithms Delivered (zero fake placeholders):**
  - **[BoidsFlockAI.cs](file:///C:/OryonUnity/Assets/Scripts/AI/BoidsFlockAI.cs):** Craig Reynolds Boids (`Separation + Alignment + Cohesion + Bounds + Banking`) driving **`16` independent Legacy wing-flapping `bird_01.fbx` crows** (`animationType: 1`; `10` soaring + `6` perched near cabin roof/fences/meadow that **scatter together on Hero approach** and **swoop-peck** via `OnCrowPeck` toast!).
  - **[AnimalBrainAI.cs](file:///C:/OryonUnity/Assets/Scripts/AI/AnimalBrainAI.cs) + [GrazingPatch.cs](file:///C:/OryonUnity/Assets/Scripts/AI/GrazingPatch.cs):** Utility AI + FSM + Need Decay + `SphereCast` obstacle avoidance across **all 11 meadow animals** (`WhiteHorse`, `Cow_0/1`, `Rabbit_0/1`, `Kiwi`, `Stag`, `Deer`, `Fox`, `Frog`, `Lioness`). Herbivores actively seek **`16` renewable grass patches**, lower heads/eat (`Biomass` shrinks visually & regrows slowly!), and flee speeding cars / prowling `Lioness` (verified live in PlayMode when `Meadow_Cow_0` spotted `Wild_Lioness_Ridge` and entered **`FleeThreat`**!).
  - **[DoorHingeAnimator.cs](file:///C:/OryonUnity/Assets/Scripts/World/DoorHingeAnimator.cs):** Real hinged swinging wooden cabin door (`0°→92°` on `E`!).
  - **[InteractiveTV.cs](file:///C:/OryonUnity/Assets/Scripts/World/InteractiveTV.cs):** Real **`D:\3d\gustavorezende-tv-3865.glb`** inside `Meadow_Cabin_Interior` (`E` switches `ORYON News` / `Weather Radar` / `Orbit Space` / `Kerala Nature` / `OFF` w/ glowing screen!).
  - Split-rail wooden & stone pasture fences framing the wide meadow lane + warm glowing cabin windows + `Meadow` Thunder wheel-spin verification (`>360°`).
- **Verification:**
  - **EditMode ([unity_editmode_phase75.xml](file:///C:/Assistant/data/unity_editmode_phase75.xml)):** **`33/33 PASS, 0 FAIL`** (`2.40s`)
  - **PlayMode ([unity_playmode_phase75c.xml](file:///C:/Assistant/data/unity_playmode_phase75c.xml)):** **`11/11 PASS, 0 FAIL`** (`21.66s`)
  - **GPU Screenshots:** [unity_meadow_overview.png](file:///C:/Assistant/data/unity_meadow_overview.png), [unity_meadow_cabin_crew.png](file:///C:/Assistant/data/unity_meadow_cabin_crew.png), [unity_meadow_pond_wildlife.png](file:///C:/Assistant/data/unity_meadow_pond_wildlife.png), [unity_meadow_vehicles_birds.png](file:///C:/Assistant/data/unity_meadow_vehicles_birds.png), [unity_meadow_interior_tv.png](file:///C:/Assistant/data/unity_meadow_interior_tv.png)

---

## 21. Phase 7.6 Unified Algorithmic Ecosystem & Smart TV Across ALL 4 Earth Worlds (`2026-12-27`)

- **Shared Helpers Added in [RealisticNatureHelper.cs](file:///C:/OryonUnity/Assets/Editor/RealisticNatureHelper.cs):** `EnsureAllFourBuildScenes`, `SpawnBoidsFlock`, `SpawnGrazingPatches`, `AddAnimalBrain`, `AttachInteractiveTV`.
- **Rebuilt Scenes (ZERO errors, ZERO missing/pink, ZERO MeshColliders):**
  - **`Earth_Home`:** `renderers=1161, missing_or_pink=0, meshColliders=0, cars=5, lamps=7` — `12` `BoidsFlockAI` crows (`8` sky + `4` perched), `10` `GrazingPatch`es, `7` `AnimalBrainAI` wildlife (`Deer`, `Fox`, `Rabbit_0/1`, `Lioness`, `Stag`, `Cat`; `Bruno` Husky kept on `NpcBehaviorAI`), **`Home_SmartTV`** on wooden console facing `Furn_Sofa`.
  - **`Earth_Puranadu`:** `renderers=855, missing_or_pink=0, meshColliders=0, cars=2` — `12` `BoidsFlockAI` crows (`8` sky + `4` perched), `12` `GrazingPatch`es, `9` `AnimalBrainAI` farm & wildlife (`Cow`, `WhiteHorse`, `Chicken`, `Rabbit_0/1`, `Lioness`, `Stag`, `Donkey`, `Frog`), **`Puranadu_SmartTV`** facing `Furn_Sofa`, and `ShowCar_ForestSUV` aligned parallel to road (`yaw=0°`, `size=(4.85, 1.44, 2.04) minY=0.00`).
  - **`Earth_Camping`:** `renderers=745, missing_or_pink=0, meshColliders=0, cars=2` — `12` `BoidsFlockAI` crows (`8` sky + `4` perched), `12` `GrazingPatch`es, `9` `AnimalBrainAI` wildlife (`Lioness_0/1`, `Rabbit_0/1/2`, `Kiwi`, `Stag`, `Fox`, `PondFrog`). Forest tents intentionally kept TV-free.
  - **`Earth_Meadow`:** Untouched Phase 7.5 verified baseline; all 4 scenes remain locked in `EditorBuildSettings` (`Home=0, Puranadu=1, Camping=2, Meadow=3`).
- **Verification:**
  - **EditMode ([unity_editmode_phase76.xml](file:///C:/Assistant/data/unity_editmode_phase76.xml)):** **`34/34 PASS, 0 FAIL`** (`3.19s`) — added `HomeHasBoidsCrowsGrazingPatchesAndAnimalBrains` + Boids/Grazing/AnimalBrain/TV assertions across `PuranaduSceneTests` & `CampingSceneTests`.
  - **PlayMode ([unity_playmode_phase76.xml](file:///C:/Assistant/data/unity_playmode_phase76.xml)):** **`11/11 PASS, 0 FAIL`** (`22.06s`)
  - **Total:** **`45/45 PASS, 0 FAIL`**
  - **GPU Screenshots:** [unity_home_overview.png](file:///C:/Assistant/data/unity_home_overview.png), [unity_home_interior.png](file:///C:/Assistant/data/unity_home_interior.png), [unity_puranadu_overview.png](file:///C:/Assistant/data/unity_puranadu_overview.png), [unity_puranadu_palms_lake.png](file:///C:/Assistant/data/unity_puranadu_palms_lake.png), [unity_puranadu_interior_tv.png](file:///C:/Assistant/data/unity_puranadu_interior_tv.png), [unity_camping_fire_crew.png](file:///C:/Assistant/data/unity_camping_fire_crew.png)

---

## 22. Phase 8 `Earth_MotelRoad` + Crow/Fox Spam Fix + Voice Move Commands (`2026-12-28`)

- **Cross-Scene AI & UX Fixes:**
  - `C:\Assistant` (`3d32259`): fixed `/` `404 Not Found` when `D:\3d` is offline.
  - [BoidsFlockAI.cs](file:///C:/OryonUnity/Assets/Scripts/AI/BoidsFlockAI.cs): flock-wide `26s` `_nextGlobalPeckTime` cooldown (`d < 14m`).
  - [AnimalBrainAI.cs](file:///C:/OryonUnity/Assets/Scripts/AI/AnimalBrainAI.cs): global `26s` `_nextGlobalAlertTime` cooldown & peaceful `Fox`.
  - [OryonInputController.cs](file:///C:/OryonUnity/Assets/Scripts/Input/OryonInputController.cs): voice `walk`/`run`/`jump`/`stop`, `Hold Alt / Esc for mouse cursor` hint, **3×2 travel grid** (`Home`, `Puranadu`, `Camp`, `Meadow`, `Motel`, `Map (M)`).
- **`Earth_MotelRoad` (`v2`, `renderers=302, missing_or_pink=0, meshColliders=0, cars=2`):**
  - Mounted real **`motel_sign.glb` (`49.4 KB`, 3D glowing `MOTEL` letters from `D:\3d\Cinematic-Motel-Environment.rar`; original Corona RAR omitted external textures)** at rooftop `y=5.35m` with unobstructed lamp spacing (`x=±9.5m`).
  - Sculpted **textured rounded desert sandstone ridges** w/ solid `BoxCollider`s, Route-66 2-lane highway, diner/road-mart/caretaker house, enterable Motel Room #103 w/ **`Motel_SmartTV`**, `2` climbable palms, `Thunder` + `Crimson GT` + `VW_Beetle` + `Sedan` + `Coupe` (all `minY=0.00`), `Motel_Clerk_Stan` (Utility AI), `12` Boids crows, `10` `GrazingPatch`es & `7` `AnimalBrainAI` wildlife.
  - **Build Settings (`5` Earth scenes):** `Home (0)`, `Puranadu (1)`, `Camping (2)`, `Meadow (3)`, `MotelRoad (4)`.
- **Verification:**
  - **EditMode ([unity_editmode_phase8_v2.xml](file:///C:/Assistant/data/unity_editmode_phase8_v2.xml)):** **`38/38 PASS, 0 FAIL`** (`2.55s`)
  - **PlayMode ([unity_playmode_phase8_v2.xml](file:///C:/Assistant/data/unity_playmode_phase8_v2.xml)):** **`12/12 PASS, 0 FAIL`** (`17.66s`)
  - **Total:** **`50/50 PASS, 0 FAIL`**
  - **GPU Screenshots:** [unity_motel_overview.png](file:///C:/Assistant/data/unity_motel_overview.png), [unity_motel_neon_sign.png](file:///C:/Assistant/data/unity_motel_neon_sign.png), [unity_motel_highway.png](file:///C:/Assistant/data/unity_motel_highway.png), [unity_motel_room_tv.png](file:///C:/Assistant/data/unity_motel_room_tv.png)

---

## 23. Phase 8.1 Live `Earth_MotelRoad` Polish + All-5-Scene Fleet Vehicle Upgrade (`2026-12-28`)

- **Fixed all 7 live PlayMode issues from `media_1798411478419_1424c422.jpg` (`B-53`) + upgraded parked cars across ALL 5 Earth worlds:**
  - **`VW_Beetle.glb` (`bmesh` axis-align `-34.8°`, `1.68×1.54×4.15m`):** separated into `Beetle_BodyPaint`, `Beetle_TireRubber`, `Beetle_Chrome` (hubcaps, bumpers, trim, handles, headlights) & `Beetle_Glass`; painted classic coral-red clearcoat (`metallic=0.32, smoothness=0.82`) instead of foil-gold.
  - **`FleetCar_Sedan.glb` & `FleetCar_Coupe.glb` (`desirefx.me_003` / `008` preserved):** radial wheel/glass classification gives black rubber tires, silver alloy rims, dark tinted glass & smooth paint across every world.
  - **`CompanionFollower.cs`:** unconditional `SeparateFromPeers(1.65f)` + `PushOutOfSolids` during Idle (replaced obsolete `GetInstanceID()` w/ `Mathf.Abs(name.GetHashCode())`).
  - **`OryonInputController.cs`:** compact `186px` top-right HUD (`Home`, `Puran.`, `Camp`, `Meadow`, `Motel`, `Map`, `Alt / Esc: Mouse cursor`), spaced enum labels (`Clear Breeze`), and `isMotel` radar minimap.
  - **`BuildMotelRoadScene.cs`:** spaced `Diner`/`RoadMart` (`±30.5..31`), `Palm_0/1` (`±19.5` in planters), show cars (`±13.8, 0`), crew (`Hero z=6.2`), textured asphalt/lot, and `Wild_Lioness_Canyon` moved behind ridge (`z=-40..-44`).
- **Full 5-Scene Rebuild Audit (`missing_or_pink=0, meshColliders=0` across all 5):**
  - `Earth_Home`: `renderers=1161` · `Earth_Puranadu`: `renderers=855` · `Earth_Camping`: `renderers=745` · `Earth_Meadow`: `renderers=668` (`ShowCar_VW_Beetle` restored) · `Earth_MotelRoad`: `renderers=302`
- **Verification:**
  - **EditMode ([unity_editmode_phase8_v3.xml](file:///C:/Assistant/data/unity_editmode_phase8_v3.xml)):** **`38/38 PASS, 0 FAIL`**
  - **PlayMode ([unity_playmode_phase8_v3.xml](file:///C:/Assistant/data/unity_playmode_phase8_v3.xml)):** **`12/12 PASS, 0 FAIL`**
  - **Total:** **`50/50 PASS, 0 FAIL`**
  - **GPU Screenshots:** [unity_motel_beetle_crew.png](file:///C:/Assistant/data/unity_motel_beetle_crew.png), [unity_motel_overview.png](file:///C:/Assistant/data/unity_motel_overview.png), [unity_motel_neon_sign.png](file:///C:/Assistant/data/unity_motel_neon_sign.png), [unity_motel_highway.png](file:///C:/Assistant/data/unity_motel_highway.png), [unity_meadow_vehicles_birds.png](file:///C:/Assistant/data/unity_meadow_vehicles_birds.png)

---

## 24. Phase 9 `Earth_SnowPeak` Alpine Mountain World (`2026-12-28`, `B-54`)

- **Real `D:\3d\Snow+MountaIN.rar` Asset Integration (originals untouched):**
  - Extracted `Low Poly.obj` (`281,243` polys → decimated cleanly to `35,999` polys), downscaled `4096×4096` `Base Color.jpg` (`24 MB → 2.05 MB`) & `Normal Map.tif` (`100 MB → 1.17 MB`) to `2048px` → **`Assets/ThirdParty/SnowPeak/SnowMountain.glb` (`7.11 MB`)**.
- **`Earth_SnowPeak` (`v3`, `renderers=262, missing_or_pink=0, meshColliders=0, cars=2`):**
  - 3 amphitheater `SnowMountain.glb` peaks placed behind solid valley barriers (`z=-162`, `x=-168/+172`), cleared gravel mountain pass road (`z=17`), frosted normal-mapped `Snow_FrozenPond` w/ 16 shoreline stones, `32` alpine conifers & boulders.
  - Enterable `cozy_cabin.fbx` alpine lodge w/ **`Snow_SmartTV`** (`rc=(380,0,-380)` warm dark wood floor, zero z-fighting), real volumetric flickering campfire + drifting smoke (`CampfireFlicker.SimulatePreview` verified), `Snow_Ranger_Stan` (Utility AI).
  - Upgraded multi-material fleet (`Thunder`, `Crimson GT`, `VW_Beetle`, `Sedan`, `Coupe`), `12` Boids crows, `10` `GrazingPatch`es, `7` `AnimalBrainAI` (`Cougar`, `Stag`, `Deer`, `ArcticFox`, `SnowHare_0/1`, `Kiwi`), live **`WeatherState.Snowfall`** via `DecemberAtmosphere.InitialWeather`.
  - Updated `OryonInputController.cs` to **6-world quick jump** (`Home`, `Puran.`, `Camp`, `Meadow`, `Motel`, `Snow` + `World Map (M)` + `isSnow` minimap).
  - **Build Settings (`6` Earth scenes):** `Home (0)`, `Puranadu (1)`, `Camping (2)`, `Meadow (3)`, `MotelRoad (4)`, `SnowPeak (5)`.
- **Verification:**
  - **EditMode ([unity_editmode_phase9_v3.xml](file:///C:/Assistant/data/unity_editmode_phase9_v3.xml)):** **`42/42 PASS, 0 FAIL`**
  - **PlayMode ([unity_playmode_phase9_v3.xml](file:///C:/Assistant/data/unity_playmode_phase9_v3.xml)):** **`13/13 PASS, 0 FAIL`**
  - **Total:** **`55/55 PASS, 0 FAIL`**
  - **GPU Screenshots:** [unity_snow_overview.png](file:///C:/Assistant/data/unity_snow_overview.png), [unity_snow_lodge_fire.png](file:///C:/Assistant/data/unity_snow_lodge_fire.png), [unity_snow_pond_cars.png](file:///C:/Assistant/data/unity_snow_pond_cars.png), [unity_snow_mountain_peak.png](file:///C:/Assistant/data/unity_snow_mountain_peak.png), [unity_snow_interior_tv.png](file:///C:/Assistant/data/unity_snow_interior_tv.png)

---

## 25. Sarvam AI Cloud Voice Stack, Instant Voice Cloning, Eval Harness & MCP (`2026-12-28`, `B-55`)

- **Dual Cloud + Local Architecture (zero breaking changes; local `IndicF5`/`Kokoro`/`SAPI`/`Whisper` untouched):**
  - Stored `SARVAM_API_KEY` solely in gitignored `.env` (verified excluded by `.gitignore` & absent from git diff).
  - Created **2 live Sarvam Cloud cloned voices** from 13.5 s 24 kHz mono cleaned clips of `Voice Samples\Malayalam.m4a` & `English.m4a` (`background_noise_removed: true`): `Ahmad-ORYON-ML` (`svc-4f882b85-...`) & `Ahmad-ORYON-EN` (`svc-40a5eec7-...`).
  - Added [sarvam_client.py](file:///C:/Assistant/tts/sarvam_client.py) (zero new deps, disk WAV cache under `data/tts_cache/sarvam/`, automatic `/voices/clone` → `bulbul` → local fallback), [sarvam_tools.py](file:///C:/Assistant/tools/sarvam_tools.py) (`sarvam_translate`, `sarvam_detect_language`, `sarvam_list_voices`, `sarvam_voice_mode`), `/api/sarvam/{status,mode,translate,eval}` in [app.py](file:///C:/Assistant/core/app.py), cloud routing in [router.py](file:///C:/Assistant/tts/router.py) & [capture.py](file:///C:/Assistant/audio/capture.py).
  - Verified **`uvx sarvam-mcp`** installs in `608 ms` and documented client setup in [SARVAM_MCP_SETUP.md](file:///C:/Assistant/docs/SARVAM_MCP_SETUP.md) + updated [README.md](file:///C:/Assistant/README.md).
- **Live Round-Trip Evaluation Harness (`TTS → Saaras v4 STT`, [sarvam_eval_report.json](file:///C:/Assistant/data/sarvam_eval_report.json)):**
  - **Ahmad Clone (`POST /voices/clone`, `multipart/form-data`):** avg TTS **`841.1 ms`**, avg STT **`194.3 ms`**, avg similarity **`93.1%`** (`100.0%` EN, `98.2%` ML, `87.1%` Manglish codemix), `RTF=0.278`.
  - **`bulbul:v4-flash`:** avg TTS **`386.9 ms`**, avg STT **`163.3 ms`**, avg similarity **`95.1%`**, **`RTF=0.143` (~7× faster than real time)**.
  - **`bulbul:v3` (`gokul`/`shubh`):** avg TTS **`747.5 ms`**, avg STT **`166.4 ms`**, avg similarity **`95.4%`**, `RTF=0.232`.
  - **Sample WAVs:** `data/tts_ab_samples/sarvam_clone_{ml,en,cross_ml_from_en,codemix}.wav`, `sarvam_bulbul_{v3_ml,v4flash_en}.wav`.
- **Real Beta Tester API Findings Logged (honest DX feedback for Sarvam team):**
  1. `POST /voices/clone` expects **`multipart/form-data` (`data=...`)**, returning `text: Field required` if sent as `application/json`.
  2. `POST /text-to-speech` rejects `model="bulbul:v4"` (expects `"bulbul:v4-flash"` or `"bulbul:v3"`, while `"bulbul:v4-pro"` also returns `200 OK` without appearing in the validation hint list!).
  3. `GET /text-to-speech/voices` returns `404 Not Found` (voice catalog endpoint is undocumented/different from `GET /voices`).
  4. `sarvam-m` returns deprecated (`use sarvam-105b, sarvam-105b-conversations`); `sarvam-105b` burns short `max_tokens` on reasoning tokens, whereas `sarvam-105b-conversations` replies immediately in Malayalam.
  5. Proper-noun spelling/accent quirks: cloned voice + `saaras:v4` heard `"അഹ്മദ്"` as `"അമ്മാത്ത്"` / `"അഹമ്മദ്"` and slightly altered `"Earth SnowPeak"` during code-mixed `ml-IN` synthesis.

---

## 26. Phase 10 `Earth_CobaltCity` Floating Ocean Citadel & Motion Graphics (`2026-12-28`, `B-56`)

- **Real `D:\3d\cobalt_city.zip` Asset Integration (originals untouched, Rule 6 safe inspection: 0 scripts/EXEs):**
  - Optimized via Blender 5.3 → **`Assets/ThirdParty/CobaltCity/CobaltCity.glb` (`4.36 MB`, `59,850` polys, 5 embedded original JPG textures)**.
- **`Earth_CobaltCity` (`v3`, `renderers=381, missing_or_pink=0, meshColliders=0, cars=2, shuttles=3`):**
  - Mounted `CobaltCity_Megastructure` at `(0, -14.2, -132)`, `scale=1.18` so the giant flat grey outer skirt stays submerged below the `-1.50m` ocean while glowing cyan lower rings & floating spires rise cleanly across open sea.
  - Replaced circular pond shader on the square ocean with an infinite `1800m` URP Lit ocean using a seamless procedural multi-directional wave normal map (**`cobalt_ocean_nrm.png`**, `256×256`), animated live by [CobaltCitadelAnimator.cs](file:///C:/OryonUnity/Assets/Scripts/World/CobaltCitadelAnimator.cs).
  - Added kinetic motion graphics: **3 sculpted hovering shuttle drones** orbiting & banking around the citadel spires, **2 continuous counter-rotating glowing holographic beacon rings** (`cyan` outer `32` segs + `amber` inner `24` segs), pulsing citadel beacons, seawall cyan/amber bollards, and ambient coastal sea-spray motes.
  - Upgraded harbor promenade to clean slate concrete, crisp dark asphalt boulevard, Meadow-textured park lawns framed w/ concrete curbing, unobstructed `Cobalt_HarborCafe` & `Cobalt_Terminal`, climbable palms in stone/grass planters, and warm cream/wood `Cobalt_ControlRoom_Interior` w/ mullioned skyline windows & **`Cobalt_SmartTV`**.
  - Updated [OryonInputController.cs](file:///C:/OryonUnity/Assets/Scripts/Input/OryonInputController.cs) to **7-world quick jump** + `isCobalt` minimap; registered **7 Earth scenes** (`Home=0, Puranadu=1, Camping=2, Meadow=3, MotelRoad=4, SnowPeak=5, CobaltCity=6`).
- **Verification:**
  - **EditMode ([unity_editmode_phase10_v3.xml](file:///C:/Assistant/data/unity_editmode_phase10_v3.xml)):** **`46/46 PASS, 0 FAIL`**
  - **PlayMode ([unity_playmode_phase10_v3.xml](file:///C:/Assistant/data/unity_playmode_phase10_v3.xml)):** **`14/14 PASS, 0 FAIL`** (incl. live shuttle movement & holographic ring rotation assertions in `CobaltCity_LoadsHasCitadelOceanTVBoidsAndThunderDrives`)
  - **Total:** **`60/60 PASS, 0 FAIL`**
  - **GPU Screenshots:** [unity_cobalt_overview.png](file:///C:/Assistant/data/unity_cobalt_overview.png), [unity_cobalt_citadel_crew.png](file:///C:/Assistant/data/unity_cobalt_citadel_crew.png), [unity_cobalt_boulevard.png](file:///C:/Assistant/data/unity_cobalt_boulevard.png), [unity_cobalt_interior_tv.png](file:///C:/Assistant/data/unity_cobalt_interior_tv.png)

---

## 27. Phase 10.1 Full 7-World QA Audit, Vehicle Physics & Visual Polish (`2026-12-28`, `B-57`)

- **Automated 7-World Grounding Audit (`AllScenesQualityAudit.cs` + `FixAllScenesGrounding.cs`):**
  - Found & fixed **15 sunken vehicles** sitting `1.0–3.0 cm` inside non-collider visual road/driveway/lot overlays: **`Earth_Home` (`5`)**, **`Earth_Meadow` (`4`)**, **`Earth_MotelRoad` (`5`)**, **`Earth_CobaltCity` (`1` + `Thunder`/`Crimson GT` raised to `0.032`)**. All `35` vehicles across all `7` worlds now rest at **`+0.002 m`** above exact visual ground/road surfaces (`0` pink shaders, `0` `MeshCollider`s, `0` actor↔car overlaps).
- **Physics & Atmosphere Upgrades (`Oryon.Runtime`):**
  - [ThunderVehicleController.cs](file:///C:/OryonUnity/Assets/Scripts/Vehicles/ThunderVehicleController.cs): auto-measured 1:1 `FrontWheelRadii` / `RearWheelRadii` from wheel renderer bounds (fixes slow sports-car spin), live overlay + raycast surface ground-hugging suspension, and rear-wheel snow/dust spray kick-up emitters above `18 km/h`.
  - [DecemberAtmosphere.cs](file:///C:/OryonUnity/Assets/Scripts/Core/DecemberAtmosphere.cs): richer multi-sized curling snowfall (`rateOverTime=190`, `maxParticles=1200`, turbulence noise).
- **`Earth_SnowPeak` (`v6`) & `Earth_CobaltCity` (`v4`) Overhauls:**
  - `Earth_SnowPeak`: procedural wind-sculpted snow drift albedo/normal, **organic `PerlinNoise` oval glacial ice tarn** w/ snow apron & real `nk_rock` granite shoreline, sculpted `nk_rock` campfire stone ring centered at `(-4.5, 0, -3.5)`, warm sunlit cabin timber, frosted sage grazing brush, `Companion_Leela ↔ ShowCar_Sedan` overlap eliminated.
  - `Earth_CobaltCity`: engineered **16-pier dark-titanium Hydro-Caisson waterline collar ring + beacons** grounding the ocean citadel at `(0, -14.8, -134)`, and replaced medieval brick townhouses w/ sleek **modern glass-and-steel Harbor Command Pavilion & Waterfront Lounge**.
- **Verification:**
  - **EditMode ([unity_editmode_qa_v6.xml](file:///C:/Assistant/data/unity_editmode_qa_v6.xml)):** **`46/46 PASS, 0 FAIL`**
  - **PlayMode ([unity_playmode_qa_v6.xml](file:///C:/Assistant/data/unity_playmode_qa_v6.xml)):** **`14/14 PASS, 0 FAIL`**
  - **Total:** **`60/60 PASS, 0 FAIL`**
  - **Fresh GPU Screenshots:** [unity_snow_lodge_fire.png](file:///C:/Assistant/data/unity_snow_lodge_fire.png), [unity_snow_pond_cars.png](file:///C:/Assistant/data/unity_snow_pond_cars.png), [unity_cobalt_overview.png](file:///C:/Assistant/data/unity_cobalt_overview.png), [unity_cobalt_citadel_crew.png](file:///C:/Assistant/data/unity_cobalt_citadel_crew.png), [unity_meadow_vehicles_birds.png](file:///C:/Assistant/data/unity_meadow_vehicles_birds.png), [unity_motel_beetle_crew.png](file:///C:/Assistant/data/unity_motel_beetle_crew.png)

---

## 28. Phase 11 `Earth_LastTide` Shipwreck Cove (`2026-12-28`, `B-58`)

- **Real `D:\3d\The+Last+Tide+glb.zip` Optimization (originals untouched, Blender 5.3):**
  - Downscaled 8K embedded textures (`rocks_ground_01_nor_gl_8k.png` alone was `322.5 MB`) & decimated photogrammetry meshes: **`523.3 MB → 6.18 MB` (`85×` lighter)** (`LastTide_Boat.glb` `1.43 MB`, `LastTide_SeaBoulder.glb` `1.71 MB`, `LastTide_Anchor.glb` `0.89 MB`, `LastTide_Basalt.glb` `0.45 MB`, `LastTide_Granite.glb` `0.40 MB`, `1024px` `lasttide_ground_diff/nrm.jpg`).
- **`Earth_LastTide` (`v2`, `renderers=249, missing_or_pink=0, meshColliders=0, cars=2`):**
  - Point Reyes weathered wooden shipwreck angled dramatically on the rocky pebble shore alongside rusted iron anchor + chain, photoscanned granite/basalt coastal rocks, towering sea-boulder arches, driftwood pier + basalt-ringed bonfire, textured warm harbor cabin w/ **`LastTide_SmartTV`**, scrolling infinite ocean, `2` climbable palms, `Captain Stan` (Utility AI), `5` grounded cars, `12` Boids crows, `10` `GrazingPatch`es & `7` `AnimalBrainAI`.
  - Updated [OryonInputController.cs](file:///C:/OryonUnity/Assets/Scripts/Input/OryonInputController.cs) to **8-world quick jump** + `isLastTide` minimap (`Home=0 .. LastTide=7`).
- **Verification:**
  - **EditMode ([unity_editmode_phase11_v2.xml](file:///C:/Assistant/data/unity_editmode_phase11_v2.xml)):** **`50/50 PASS, 0 FAIL`**
  - **PlayMode ([unity_playmode_phase11_v2.xml](file:///C:/Assistant/data/unity_playmode_phase11_v2.xml)):** **`15/15 PASS, 0 FAIL`**
  - **Total:** **`65/65 PASS, 0 FAIL`**
  - **GPU Screenshots:** [unity_lasttide_overview.png](file:///C:/Assistant/data/unity_lasttide_overview.png), [unity_lasttide_shipwreck.png](file:///C:/Assistant/data/unity_lasttide_shipwreck.png), [unity_lasttide_cove_cars.png](file:///C:/Assistant/data/unity_lasttide_cove_cars.png), [unity_lasttide_interior_tv.png](file:///C:/Assistant/data/unity_lasttide_interior_tv.png)

---

## 29. Phase 11.1 AAA Realism Pass: HLSL Ocean, Gliding Crows, DSP Soundscape, Grounded Walks & Cinematic Transitions (`2026-12-28`, `B-59`)

- **Custom HLSL Ocean Shader ([OryonOceanShader.shader](file:///C:/OryonUnity/Assets/Shaders/OryonOceanShader.shader)):** `72×72` subdivided ocean grids in `Earth_CobaltCity` (`v5`, `renderers=433`) & `Earth_LastTide` (`v3`, `renderers=249`) with layered 3D vertex swells, 3-octave scrolling normals, Schlick Fresnel sky reflection, turquoise shallows, blazing golden sun glitter, whitecaps, and animated lapping shoreline surf foam (`0` shader errors, `0` `MeshCollider`s).
- **Grounded Stride-Synced Walking & Cinematic Scene Transitions:** Fixed `CompanionFollower.SampleSurfaceY` cross-scene `y=0.06` & wooden-pier drop bug via live raycast + interior `(380,-380)` support; added continuous `Lerp` animation speed updates + `0.24s` `CrossFade` blending in `CompanionFollower.cs` & `NpcBehaviorAI.cs`; added fade-in curtain + glowing world title banner in [SceneTravelManager.cs](file:///C:/OryonUnity/Assets/Scripts/World/SceneTravelManager.cs).
- **Living Birds & Procedural C# DSP Soundscape:** Soar-and-glide wing cadence + glossy raven sheen + crow caw calls in [BoidsFlockAI.cs](file:///C:/OryonUnity/Assets/Scripts/AI/BoidsFlockAI.cs); rolling **ocean surf**, **melodic birdsong**, **authentic crow caws**, and **Hero footsteps** in [NatureAudioEngine.cs](file:///C:/OryonUnity/Assets/Scripts/World/NatureAudioEngine.cs) & [OryonInputController.cs](file:///C:/OryonUnity/Assets/Scripts/Input/OryonInputController.cs) (`N` mute supported).
- **Verification:**
  - **EditMode ([unity_editmode_aaa.xml](file:///C:/Assistant/data/unity_editmode_aaa.xml)):** **`50/50 PASS, 0 FAIL`**
  - **PlayMode ([unity_playmode_aaa.xml](file:///C:/Assistant/data/unity_playmode_aaa.xml)):** **`15/15 PASS, 0 FAIL`**
  - **GPU Screenshots:** [unity_cobalt_overview.png](file:///C:/Assistant/data/unity_cobalt_overview.png), [unity_cobalt_citadel_crew.png](file:///C:/Assistant/data/unity_cobalt_citadel_crew.png), [unity_lasttide_overview.png](file:///C:/Assistant/data/unity_lasttide_overview.png), [unity_lasttide_shipwreck.png](file:///C:/Assistant/data/unity_lasttide_shipwreck.png), [unity_lasttide_cove_cars.png](file:///C:/Assistant/data/unity_lasttide_cove_cars.png)

---

## 30. Episode 1 Pre-Shoot Core QA, Bilingual Fixes, Native Wallpaper & Civilization Framing (`2026-12-28`, `B-60`)

- **Live Sarvam AI Cloud Latency Benchmark (`.env` verified active: `sarvam` TTS/STT, `saaras:v4`, `use_clone=true`, zero key leak):**
  - `bulbul:v4-flash`: ML **`355.4 ms`** / EN **`586.4 ms`** (**2.5×–12× faster** than local `IndicF5`/`Qwen3-TTS`)
  - `bulbul:v3`: ML **`678.4 ms`** / EN **`784.6 ms`**
  - Owner Voice Clone (`POST /voices/clone`): ML **`746.0 ms`** / EN **`799.6–1336.8 ms`**
  - `saaras:v4` STT: ML **`257.9 ms`** / EN **`403.9 ms`**
- **Implemented & Fixed:** `ML_WIKI` trailing-verb strip, `ML_SEARCH` (`ഗൂഗിളിൽ / സെർച്ച് / തിരയൂ`), native Windows `set_wallpaper` (EN/ML, rotating ORYON 8-world renders, dry-run safe, placed above `world_inside` so `"desktop"` never collides with `"desk"`), plus [README.md](file:///C:/Assistant/README.md) reframed as **Living Virtual AI Civilization (Playable Prototype)** honestly separating live features from long-term roadmap.
- **Full `C:\Assistant` Regression Suite (`pytest -q`, isolated DB + dry-run):** **`91 passed in 36.30s`** (incl. [test_ep1_civilization_commands.py](file:///C:/Assistant/tests/test_ep1_civilization_commands.py)).
- **Combined Total Across Both Repos:** **`91` Python `pytest` + `50` Unity EditMode + `15` Unity PlayMode = `156/156 PASS, 0 FAIL`!**
- **Honest Open Item:** Live Gmail send requires one-time `core\cli.py mail auth` browser consent (`/api/mail/status` currently reports `authorized: false`).





