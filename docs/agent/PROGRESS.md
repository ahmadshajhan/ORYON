# Progress (the agent keeps this current)

Current phase: Continuous lofted `TechLead` lab coat mantle verified in URP + `Home`/`Puranadu`/`Camping`/`Meadow`/`MotelRoad` sheets & quests (`58/58` EditMode, `21/21` PlayMode)
Current task: Checkpoint commit on `oryon-v2`
Branch: `oryon-v2` (both `C:\Assistant` and `C:\OryonUnity`; `main` and `fix/oryon-phases` untouched)

## Baseline verified on Windows (2026-12-31, RTX 5050 8GB VRAM, 15.7GB RAM)
- Blender `5.3.1` (`6dba84d904e6`), Python `3.13.13`, Rigify available; Unity `6000.7.1f1`
- Baseline `C:\Assistant\.venvs\core\Scripts\python.exe -m pytest -q`: `126 passed in 65.74s`
- Baseline `python tools/agent/ws_gate.py`: **FAIL** (foreign origin accepted; no-origin/no-token accepted)
- Baseline `python tools/agent/brain_gate.py`: **FAIL** (`0.8%` decisions changed, `+0.0002` wellbeing gain, `0.0071 vs 0.0081`)
- Silent `except` handlers (`pass`/`continue`) in `core/ tools/ llm/ tts/ mail/`: `38`
- GLB audit finding: ALL existing character GLBs had `0` shape keys and Legacy `Animation`; visual rendering in Blender 5.3 also uncovered that `Leela.glb`, `George.glb`, `Ped_Mike.glb`, and `Ped_Stan.glb` are **mech robots**, not humans. The 3 real distinct human bases are `Ped_Male.glb`, `Ped_Female.glb` (1348), and unused `D:\3d\quaternius_cc0-female-character-1349.glb`.

## Done (task, check command, result, evidence file)
- **Agent pack + real Blender/quality skills installed on `oryon-v2`**
  - Unpacked `D:\3d\ORYON-agent-pack.zip` into `C:\Assistant` (`AGENTS.md`, `START_HERE.md`, `docs/agent/`, `tools/agent/`, `.agents/skills/oryon-*`).
  - Installed 15 real Blender pipeline/QA/animation/rigging/facial/export/LOD/material skills from `EL4CTEO/blender-skills` + 10 technical/Unity/QA skills from `arjun988/blender-skills` (excluded unrelated genre/horror/retro/chibi/world style presets).
  - Verified `run_in_blender.py --tool env_report -- --limit 5` on Blender `5.3.1` (`ok: true`, `rigify_available: true`).
- **Phase 0: shared auth, Origin/Host checks, remove `confirm_latest`, portable tests & CI**
  - Added `core/auth.py` (per-launch random token in `data/.session_token`, constant-time compare, loopback Host + Origin check, `CONFIRM_TTL_SECONDS = 60`).
  - Enforced shared check on `/api/*`, `/d3d/*`, and `/ws` in `core/app.py`; removed `confirm_latest`; defaulted `approved` to `False`; expired stale confirmations (`410 Gone`). Updated `core/state.py` (added `is_expired`, `expire_stale_confirmations`, logging instead of silent `except`), `hud/src/App.tsx`, `scripts/oryon_tray.py`, `OryonBackendBridge.cs` (both repos), and test clients.
  - Replaced hardcoded `C:\Assistant` paths in `tests/test_phase1_startup_state.py`, `tests/test_phase3_world_placement.py`, and `tests/test_qa_suite_white_black_sec.py`. Added `.github/workflows/ci.yml`.
  - Check: `python tools/agent/ws_gate.py` -> **PASS (exit 0)** (`foreign website origin, no token: refused`; `no origin, no token: refused`).
  - Check: `pytest tests/test_security_auth.py` -> **11 passed**.
  - Check: `pytest` (14 unit/security/phase suites, 63 tests) -> **63 passed in 14.49s**.
  - Check: `pytest tests/test_qa_suite_white_black_sec.py -k "not bb_voice_command"` -> **14 passed in 8.06s** (0 secret leaks across both repos).
- **Phase 2: persistent memory retrieval, goal replanning, model-steered world model**
  - Added `core/agent_memory.py` (`AgentMemoryStore` with recency + importance + relevance retrieval, EN/ML token matching, `reflect()`, `GoalPlanner` with Reflexion-style detour replanning).
  - Wired `AgentMemoryStore` into `core/agent_hub.py` prompt (fixes AUDIT #8: `memory_log` is now retrieved and injected before LLM call) + `deterministic_memory_reply()`.
  - Upgraded `core/jepa_world.py`: structured learnable encoder with SIGReg-inspired anti-collapse variance check, uncertain weather-coupled dynamics with deterministic seeded RNG, diminishing returns on repeated actions (fixes AUDIT #7 `greet_player` spam), optimistic visit exploration, and model-dominant action scoring (`-1.35 * goal_energy`).
  - Check: `python tools/agent/brain_gate.py` (unmodified thresholds) -> **PASS (exit 0)**:
    - `PASS  decisions changed by the model: 82.0% (need >= 5%)`
    - `PASS  wellbeing gain from the model: +0.2068 (need > 0 on every seed)`
    - `PASS  prediction error vs baseline: 0.0029 vs 0.0061`
  - Check: `python tools/agent/run_character_scenarios.py` -> **13/13 PASS (exit 0)** (10/10 EN+ML memory recalls across restart, 2/2 blocked-path replans, `robot` 200-step top=`rest_recharge 78/200`, `9` distinct actions).
  - Updated `OryonLocalJepaBrain.cs` (both repos): removed sine-wave energy and 4 hardcoded banter lines; now uses Python core when online and honest `Offline Rule Mode` when offline.
- **Phase 1: Blender 5.3 Puranadu 3 distinct real humans, 21 facial shape keys, animations & palm LODs**
  - Built `tools/blender/build_puranadu_characters.py` and `tools/blender/optimize_puranadu_palm.py` (originals in `D:\3d` untouched).
  - Exports staged in `C:\OryonUnity\Assets\ThirdParty\PuranaduV2\` (`Puranadu_Kuttan.fbx`, `Puranadu_Leela.fbx`, `Puranadu_Meera.fbx`, `CoconutPalm_LOD0..2.fbx`).
  - Recorded CC0 sources in `ASSET_MANIFEST.md`.
  - Check: `EL4CTEO check_export --require-pass -- --require materials uv skin morphs animation` -> **PASS (exit 0)** on all 3 FBXs:
    - `Puranadu_Kuttan.fbx`: `1.742m`, `8,782` tris, `42` bones, `21` morphs (`20` deforming + `viseme_sil`), `24` action tracks (incl. `Talk`), `missing_uv=[]`, `missing_material=[]`
    - `Puranadu_Leela.fbx`: `1.650m`, `7,050` tris, `42` bones, `21` morphs, `24` action tracks
    - `Puranadu_Meera.fbx`: `1.660m`, `7,250` tris, `42` bones, `21` morphs, `24` action tracks (Smart UV Project generated missing UVs)
  - Check: `EL4CTEO check_export --require-pass -- --require materials uv` -> **PASS (exit 0)** on all 3 palm LOD FBXs (`259,584` -> `205,325` / `186,663` / `175,243` tris, solid intact fronds via planar dissolve; collapse/unsubdiv discarded after visual review caught shredded/lacy leaflets).
  - Visual evidence inspected: `blender/work/puranadu/previews/Puranadu_{Kuttan,Leela,Meera}_{fullbody,neutral,jawOpen,viseme_O,blink_smile}.png`, `Puranadu_Kuttan_review_sheet.png`, `blender/work/puranadu/palms/CoconutPalm_LODs_compare.png`.
  - `EL4CTEO loop_check` on `Puranadu_Kuttan`: `loops: true, pops: []` on both `Talk` and `Man_Walk` (angular velocity seam `hitches` noted for tangent polish).
  - `EL4CTEO rig_check` on `Puranadu_Kuttan`: `unweighted: 0, over_4: 0, not_normalized: 0, groups_without_bone: []` (armature scale `0.362` intentionally preserved to match animation translations).
- **Phase 1 & 3 (v3 — CC0 VRoid Studio Anime Edition, replaces stiff procedural `bmesh` prototype)**
  - Owner rightly flagged the procedural `bmesh` characters looked stiff like wood with mitt hands and blocky faces. Replaced the 9 humans with **strictly verified `CC0` VRoid Studio beta base anime models** (non-CC0 `fem_vroid.vrm` and `masc_vroid.vrm` deleted immediately!) customized in `tools/blender/build_oryon_vroid_cast.py`:
    - `Oryon_Hero` (`HairSample_Male.vrm`, `1.76m`, `24,858` tris, `91` bones, `40` fingers, `64` shape keys)
    - `Oryon_TechLead`/Leela (`Sendagaya_Shino.vrm`, `1.66m`, `31,547` tris, `148` bones, `66` shape keys)
    - `Oryon_Kai` (`HairSample_Male.vrm`, `1.44m`, `24,950` tris, `64` shape keys, black backpack)
    - `Oryon_Maya` (`Vivi.vrm`, `1.38m`, `27,654` tris, `152` bones, `66` shape keys, red bow & backpack)
    - `Oryon_Nyx` (`Sendagaya_Shibu.vrm`, `1.62m`, `36,323` tris, `129` bones, `66` shape keys, purple cat-ear headphones)
    - `Oryon_Titan` (`Sakurada_Fumiriya.vrm`, `1.94m`, `40,828` tris, `107` bones, `64` shape keys, steel pauldrons + chin beard)
    - `Oryon_Shadow` (`Sakurada_Fumiriya.vrm`, `1.91m`, `39,672` tris, `64` shape keys, dark cowl + violet irises)
    - `Oryon_Sage`/Kuttan (`Sakurada_Fumiriya.vrm`, `1.84m` body, `40,004` tris, `64` shape keys, silver beard + upright golden blue-orb staff)
    - `Oryon_Nova`/Meera (`Vita.vrm`, `1.72m`, `26,186` tris, `155` bones, `66` shape keys, elf ears + black/cyan cyber suit)
    - `Oryon_Bot` (project-authored clip-free glossy white Astro chibi bot, `0.80m`)
  - Real VRoid blendshapes aliased from embedded VRM `blendShapeMaster.blendShapeGroups` (`viseme_aa`/`jawOpen`, `viseme_E/I/O/U/PP/FF/TH/DD/kk/CH/SS/nn/RR`, `eyeBlinkLeft/Right`, `mouthSmileLeft/Right`, `browInnerUp`, `expression_angry/sorrow/fun`).
  - Vectorized `numpy` luminance-preserving texture customization preserves 100% of VRoid's real painted fabric folds, creases, hair sheen, irises, and eyelashes; all PNGs exported explicitly into `Assets/ThirdParty/OryonCast/Textures/<Name>/` with URP `_AlphaClip` on brows/eyelashes/catchlights/hair strands (double-sided hair!).
  - Relaxed natural looping clips (`Idle`, `Walk`, `Run`, `Talk`, `Wave`, `Work`) solved with world-space anatomical `pb.head -> child.head` limb aiming (with outward `L=-X, R=+X` sign fix) and naturally curled/splayed articulated 5-finger hands (`40` finger bones!).
  - Blender QA (`EL4CTEO`): **`10/10` `check_export --require-pass -- --require materials uv skin morphs animation` PASS**; **`6/6` `loop_check --require-pass` PASS** on `Oryon_Hero_Rig` (`loops: true, pops: [], hitches: []`).
  - Visual proofs inspected: `blender/work/oryon_vroid_cast/previews/{ORYON_VROID_LINEUP,ORYON_VROID_CLOSEUPS,ORYON_HERO_VISEMES}.png`, `{Oryon_Hero,Oryon_Sage,Oryon_Shadow,Oryon_Titan,Oryon_TechLead,Oryon_Nova}_fullbody.png`.
  - Unity 6000.7.1f1 integration (`UpgradePuranaduVerticalSlice.cs`, `OryonFacialLipSync.cs` updated for `J_Bip_C_Head` + all 15 visemes + real Sarvam EN/ML spectral-tilt calibration, `PuranaduVerticalSliceTests.cs`, `PuranaduVerticalSlicePlayModeTests.cs` updated to select `Face` SMR with `blendShapeCount > 0` instead of `Body` and assert `viseme_aa`/`viseme_O`/`viseme_SS`/`viseme_FF` + reset-to-zero + no body bounce):
    - `UpgradePuranaduVerticalSlice.Run` -> **exit `0`**; `CaptureScreenshots` -> **exit `0`** (`Puranadu_Leela bs=66 aaMaxDelta=0.0128`, `Puranadu_Kuttan bs=64 aaMaxDelta=0.0172`).
    - EditMode (`C:\OryonScratch\oryon_qa\edit_vroid3.xml`) -> **exit `0`, `58/58` passed, `0` failed, `0` skipped**.
    - PlayMode (`C:\OryonScratch\oryon_qa\play_vroid3.xml`) -> **exit `0`, `21/21` passed, `0` failed, `0` skipped** (including 15-viseme lip-sync test and legacy palm sway test in batch).
    - Unity 6 URP screenshots inspected: `C:\OryonScratch\oryon_qa\unity_{cast_overview,hero_relaxed,hero_speaking,leela_speaking,sage_speaking,bot_closeup}.png`.
- **Phase 0 teardown fix (`tests/test_api.py`), Phase 5 tool allow-list enforcement, Phase 4 world sheets & relays, Phase 7 ablation benchmark**
  - `core/app.py`: added `import logging`/`logger`, awaited `asyncio.gather(*runtime._bg_tasks, return_exceptions=True)` on shutdown, switched `GET /api/health/doctor` to a bounded `httpx.Client(timeout=httpx.Timeout(0.45, connect=0.25))`.
  - `core/character_policy.py` + `core/app.py` (`/api/agents/voice_command`): aligned `ASSISTANT_EXTRA_TOOLS` with all 16 real automation tools (`youtube_in_tab`, `download_wallpaper`, `screen_record`, `system_setting`, etc.) + `mail_send_confirmed`; NPCs (`leela`, `robot`, `puranadu_farmer`, `sage`, `titan`, etc.) are denied with HTTP `403`; privileged callers (`oryon`, `assistant`, `hero`) still require a valid `PendingConfirmation` (`409 confirmation_required` / `403 invalid_confirmation`) on `mail_send`, `mail_send_confirmed`, `run_shell`, and `screen_record`. Default `agent_id` when omitted is `"oryon"`.
  - `OryonFacialLipSync.cs` (mirrored to `unity_src`): added all 15 visemes (`FF`, `TH`, `DD`, `kk`, `CH`, `SS`, `nn`, `RR`) + spectral-tilt compensation (`0.65f, 1.15f, 1.55f`) calibrated against real Sarvam EN + ML WAV clips in `C:\OryonScratch\oryon_qa\LIVE_AGENT_SARVAM_*.wav`.
  - `worlds/home.md`, `worlds/camping.md` (all 6 `oryon-world-story` sections), `worlds/world_relays.json`, `core/world_relays.py`, `tests/test_world_relays.py`: persistent highway gate relay graph (`Home -> Puranadu -> Camping -> Meadow -> MotelRoad -> SnowPeak -> CobaltCity -> LastTide -> BridgeBay`).
  - `tools/agent/benchmark_ablation.py` -> `docs/agent/BENCHMARK_RESULTS.md` & `docs/agent/benchmark_results.json` (4 policies × 5 held-out seeds `100..104`):
    - `rules_only`: `well=0.6511 ± 0.0031`, `err=0.2198/0.0141`, `rep=19.4% (9.0 acts)`, `mem=0.0%`, `plan=0.0%`
    - `memory`: `well=0.6511 ± 0.0031`, `err=0.2198/0.0141`, `rep=19.4% (9.0 acts)`, `mem=100.0%`, `plan=0.0%`
    - `memory_plus_planning`: `well=0.6511 ± 0.0031`, `err=0.2198/0.0141`, `rep=19.4% (9.0 acts)`, `mem=100.0%`, `plan=100.0%`
    - `memory_plus_planning_plus_jepa`: `well=0.8392 ± 0.0090` (`+0.1881`), `err=0.0041 vs 0.0056`, `rep=27.2% (8.8 acts)`, `mem=100.0%`, `plan=100.0%`
  - Checks verified:
    - `pytest tests/test_character_tool_policy.py tests/test_api.py tests/test_security_auth.py tests/test_power_actions.py -k "not wikimedia" -v` -> **`18 passed in 7.38s` (exit `0`)**.
    - `pytest tests/test_world_relays.py tests/test_jepa_agents.py -v` -> **`6 passed in 0.55s` (exit `0`)**.
    - `python tools/agent/ws_gate.py` -> **PASS (exit `0`)**.
    - `python tools/agent/brain_gate.py` -> **PASS (exit `0`)** (`82.0%`, `+0.2068`, `0.0029 vs 0.0061`).
    - `python tools/agent/run_character_scenarios.py` -> **`13/13 PASS` (exit `0`)**.
- **Sculpted `Oryon_Sage` beard, `Oryon_TechLead` lab coat accessory, Home/Camping quest JSONs & `/api/worlds/relays` API**
  - Replaced `Oryon_Sage`'s single flat trapezoid cone with a sculpted 7-lock curved multi-strand wizard beard (`_add_lock` lofted smooth tubes, slimmed sideburns tucked back into temples, clear of open mouth).
  - Added open white lab coat collar + dual green-trimmed front lapels + split flowing back coat tail on `Oryon_TechLead` (Leela) in `tools/blender/build_oryon_vroid_cast.py`.
  - Rebuilt both via `blender --background --factory-startup --python tools/blender/build_oryon_vroid_cast.py -- --only sage,tech_lead`:
    - `EL4CTEO check_export --file Oryon_Sage.fbx --require materials uv skin morphs animation` -> **`ok: true, pass: true, errors: []`** (`40,644` tris, `107` bones, `64` morphs).
    - `EL4CTEO check_export --file Oryon_TechLead.fbx --require materials uv skin morphs animation` -> **`ok: true, pass: true, errors: []`** (`32,551` tris, `148` bones, `66` morphs).
  - Added Unity quest JSONs `Assets/Resources/Quests/home_first_flicker.json` and `Assets/Resources/Quests/camping_cedar_echoes.json` (mirrored to `unity_src/`), wired `GET /api/worlds/relays` + `POST /api/worlds/relays/{relay_id}/restore` into `core/app.py`, and injected `carry_forward_context()` into `core/agent_hub.py` prompts.
  - Checks verified:
    - `pytest tests/test_api.py tests/test_security_auth.py tests/test_character_tool_policy.py tests/test_world_relays.py tests/test_jepa_agents.py tests/test_power_actions.py -k "not wikimedia"` -> **`26 passed in 6.51s` (exit `0`)** + `ws_gate.py` **exit `0`**.
    - Unity 6 pipeline (`UpgradePuranaduVerticalSlice.Run` -> `CaptureScreenshots` -> EditMode -> PlayMode): **all 4 stages exited `0`**.
    - EditMode (`C:\OryonScratch\oryon_qa\edit_vroid4.xml`) -> **`58/58 passed, 0 failed`**.
    - PlayMode (`C:\OryonScratch\oryon_qa\play_vroid4.xml`) -> **`21/21 passed, 0 failed`**.
    - Inspected Blender proofs (`Oryon_Sage_{fullbody,viseme_aa}.png`, `Oryon_TechLead_fullbody.png`) and Unity URP shots (`unity_{sage_speaking,leela_speaking,cast_overview}.png`).
- **Continuous lofted `Oryon_TechLead` lab coat mantle + `Meadow` & `MotelRoad` world sheets/quests**
  - Replaced `Oryon_TechLead`'s 11-cube collar array and detached front lapel bars with a single continuous lofted open-coat mantle (`build_continuous_mantle`, midpoint-subdivided + smoothed U-curve over neck, shoulders, and lapels with continuous green inner piping) in `tools/blender/build_oryon_vroid_cast.py`.
  - Rebuilt `--only tech_lead`: `EL4CTEO check_export --file Oryon_TechLead.fbx --require materials uv skin morphs animation` -> **`ok: true, pass: true, errors: []`** (`32,259` tris, `148` bones, `66` morphs).
  - Added `worlds/meadow.md` & `worlds/motelroad.md` (all 6 `oryon-world-story` sections), updated `worlds/world_relays.json` (`meadow_pond`, `motel_highway`), and added Unity quest JSONs `Assets/Resources/Quests/meadow_poisoned_pond.json` & `motel_stranded_travelers.json` (mirrored to `unity_src/`).
  - Checks verified:
    - `pytest tests/test_world_relays.py -v` -> **`4 passed in 3.74s`** (DFS-verified terminal branches for all 4 quest JSONs).
    - Unity 6 pipeline (`UpgradePuranaduVerticalSlice.Run` -> `CaptureScreenshots` -> EditMode -> PlayMode): **all 4 stages exited `0`**.
    - EditMode (`C:\OryonScratch\oryon_qa\edit_vroid5.xml`) -> **`58/58 passed, 0 failed`**.
    - PlayMode (`C:\OryonScratch\oryon_qa\play_vroid5.xml`) -> **`21/21 passed, 0 failed`**.
    - Inspected Blender close-up (`Oryon_TechLead_viseme_aa.png`, `fullbody.png`) and Unity URP close-up (`unity_leela_speaking.png`, `unity_cast_overview.png`): zero slats, zero blunt floating bars, zero chest clipping.

## Honest limitations & remaining owner items
- **Close-up & scene notes (inspected in URP):**
  - `Oryon_Sage` (`unity_sage_speaking.png`): multi-strand beard completely clears his open mouth and eliminates the old flat white bib/trapezoid; side locks could be merged into one sculpted beard mesh in a future pass.
  - `Oryon_TechLead` (`unity_leela_speaking.png`): **FIXED** — continuous lofted mantle + green inner piping looks clean in close-up and mid-shot with zero slats, zero blunt tops, and zero chest clipping.
  - `unity_cast_overview.png`: legacy background Christmas tree/foliage tints appear shifted under the Editor URP lighting capture (unrelated to cast FBXs); `Earth_Puranadu.unity` retains legacy background props so `PuranaduSceneTests` stays green.
  - `Oryon_Titan`/`Oryon_Sage`/`Oryon_Shadow` share the `Sakurada_Fumiriya` base with distinct textures & accessories.
- **Live uLipSync & Ollama LLM variance:** `OryonFacialLipSync.cs` is calibrated against real Sarvam EN/ML WAV formant bands using FFT spectral tilt, but `uLipSync` UPM package (`Burst` + `Mathematics`) is not yet installed. `BENCHMARK_RESULTS.md` measures the deterministic Python stack, not live Ollama LLM paraphrasing or Unity runtime frame times.
- **Owner confirmation required before:** tagging `sarvam-submission d0c957f`; removing `D:\3d\client_secret_779633938526-*.json`; pushing to `main`; auditing remaining third-party asset licences before public release.
- **Remaining roadmap items:** remaining silent `except` handlers (38 baseline, reduced in 5+ files); world sheets & quests for `Meadow` through `Space` worlds; profiling/native optimization (Phase 6).

## Decisions and why
- Kept only real Blender/pipeline/animation/rigging/facial/QA/export/LOD skills from `EL4CTEO/blender-skills` and `arjun988/blender-skills` (excluded unrelated genre/style/world presets).
- Used planar dissolve instead of collapse/unsubdiv on `CoconutPalm` after visual PNG inspection caught shredded fronds and lacy artifacts.
- Replaced `Leela.glb` (actually a cyclops mech robot) with `Ped_Female.glb` (human) for `Puranadu_Leela`, and brought in unused `quaternius_cc0-female-character-1349.glb` for `Puranadu_Meera`.
- Left `hud/tsconfig.tsbuildinfo`, `native/oryon_world.dll`, `dist/`, `native/oryon_automate.dll`, and 3 pre-existing untracked scripts uncommitted in `C:\Assistant`, and left the 120 pre-existing dirty scene/material files uncommitted in `C:\OryonUnity`.
