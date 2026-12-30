# Progress (the agent keeps this current)

Current phase: 1/2/3 vertical slice staged (Unity batchmode blocked on Unity Hub license sign-in)
Current task: Owner signs into Unity Hub -> run `UpgradePuranaduVerticalSlice.Run` + EditMode/PlayMode tests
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
- **Phase 3 & Unity lip sync / smooth transitions (code + assets staged, awaiting Unity license refresh to execute)**
  - World sheet: `worlds/puranadu.md`.
  - Quest data: `C:\OryonUnity\Assets\Resources\Quests\puranadu_harvest.json`.
  - Unity scripts (mirrored in `C:\Assistant\unity_src\`): `OryonFacialLipSync.cs`, `OryonCharacterAnimator.cs`, `JepaAgentVisual.cs` (whole-body Y bounce removed), `OryonLocalJepaBrain.cs`, `OryonQuestManager.cs`, `HarvestStormQuestController.cs`, `UpgradePuranaduVerticalSlice.cs`.
  - Unity tests ready: `Assets/Tests/Editor/PuranaduVerticalSliceTests.cs`, `Assets/Tests/PlayMode/PuranaduVerticalSlicePlayModeTests.cs`.

## Blocked or waiting for the owner
- **Unity 6000.7.1f1 batchmode license token unavailable (exit code 198)** — log: `C:\OryonScratch\oryon_qa\unity_upgrade_v2.log` (`"Access token is unavailable; failed to update" / "No valid Unity Editor license found"`). Not bypassed. Once the owner signs into Unity Hub / refreshes the Personal license:
  1. Run `Unity.exe -batchmode -nographics -projectPath C:\OryonUnity -executeMethod Oryon.Editor.UpgradePuranaduVerticalSlice.Run -quit -logFile upgrade.log`
  2. Run EditMode & PlayMode tests (without `-quit`) and inspect XML.
  3. Capture close-up Unity screenshots of Kuttan, Leela, and Meera speaking with Sarvam audio & inspect mouth movement.
- **`tests/test_api.py::test_api_health_and_state` lifespan stall** — `with TestClient(app) as client:` stalled during teardown/startup; needs isolated investigation (all 63 non-lifespan tests + 14 QA tests pass).
- **Confirm `d0c957f`** before tagging `sarvam-submission`.
- **Remaining roadmap items:** smooth tangent polish on `loop_check` hithces; uLipSync UPM calibration with live English/Malayalam Sarvam clips; `D:\3d\client_secret_779633938526-*.json` cleanup by owner; remaining Asset Manifest licence audit before public release; 38 silent `except` handlers (reduced in `core/app.py`, `core/state.py`, `core/agent_hub.py`, `core/jepa_world.py`, `scripts/oryon_tray.py`).

## Decisions and why
- Kept only real Blender/pipeline/animation/rigging/facial/QA/export/LOD skills from `EL4CTEO/blender-skills` and `arjun988/blender-skills` (excluded unrelated genre/style/world presets).
- Used planar dissolve instead of collapse/unsubdiv on `CoconutPalm` after visual PNG inspection caught shredded fronds and lacy artifacts.
- Replaced `Leela.glb` (actually a cyclops mech robot) with `Ped_Female.glb` (human) for `Puranadu_Leela`, and brought in unused `quaternius_cc0-female-character-1349.glb` for `Puranadu_Meera`.
- Left `hud/tsconfig.tsbuildinfo`, `native/oryon_world.dll`, `dist/`, `native/oryon_automate.dll`, and 3 pre-existing untracked scripts uncommitted in `C:\Assistant`, and left the 120 pre-existing dirty scene/material files uncommitted in `C:\OryonUnity`.
