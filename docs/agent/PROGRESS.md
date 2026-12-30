# Progress (the agent keeps this current)

Current phase: Original 10-character ORYON cast built in Blender 5.3, verified in Unity 6000.7.1f1 (`79/79` tests green)
Current task: Ready for owner review; optional future polish: uLipSync live Sarvam audio calibration, `test_api.py` exit stall, owner sign-offs below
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
- **Phase 1 & 3 (v2): Original 10-character concept cast built in Blender 5.3.1, verified & integrated into Unity 6000.7.1f1**
  - Built `tools/blender/build_oryon_cast.py` matching uploaded concept sheet (`media_1798666752388_c41dd7c7.jpg`): `Oryon_Hero` (`1.76m`, `8,384` tris), `Oryon_TechLead`/Leela (`1.66m`, `8,326` tris), `Oryon_Bot`/Robot (`0.80m`, `6,236` tris), `Oryon_Kai` (`1.38m`), `Oryon_Maya` (`1.36m`), `Oryon_Nyx` (`1.54m`, `9,806` tris), `Oryon_Titan` (`1.94m`, `8,074` tris), `Oryon_Shadow` (`1.88m`, `1,568` tris), `Oryon_Sage`/Kuttan (`1.84m`, `8,272` tris), `Oryon_Nova`/Meera (`1.72m`, `6,642` tris).
  - Exact facial/mouth rig: continuous 24-segment closed oval lip ring (zero corner gaps), recessed dark oral cavity + upper teeth arch + coral tongue with `-Y` outward face normals for Unity `Cull Back`, curved contour-matching upper eyelids + dark upper lash ribbons, `512×512` procedural anime iris PNGs exported explicitly for URP Lit, clip-free spherical-cap visor shell on `Oryon_Bot`, `20` clean deform bones, `20/20` nonzero facial shape keys on humans/bot (`5/20` on hooded `Shadow`), and per-frame periodic looping animations (`Idle`, `Walk`, `Run`, `Talk`, `Wave`, `Work`).
  - Parallel-transport sleeve/ribbon frames eliminated elbow pinching; sculpted beards on `Titan`/`Sage` and open Gothic hood on `Shadow` with glowing violet slanted eyes.
  - Check: `EL4CTEO check_export --require-pass -- --require materials uv skin morphs animation` -> **10/10 PASS (exit 0)**; final `Oryon_Hero.fbx` re-check after normal fix -> **exit 0**.
  - Check: `EL4CTEO rig_check` (`Hero`, `TechLead`, `Bot`, `Sage`) -> **4/4 PASS** (`unweighted: 0, over_4: 0, not_normalized: 0, weights_on_root: 0`).
  - Check: `EL4CTEO loop_check --require-pass` on `Oryon_Hero_Rig` -> **6/6 PASS** (`Idle`, `Walk`, `Run`, `Talk`, `Wave`, `Work` all `loops: true, pops: [], hitches: [], pass: true`).
  - Blender visual proofs inspected: `blender/work/oryon_cast/previews/{ORYON_CAST_LINEUP,ORYON_CAST_CLOSEUPS,ORYON_HERO_VISEMES}.png` and `{Oryon_Bot_neutral,Oryon_Hero_fullbody,Oryon_Sage_fullbody,Oryon_Shadow_fullbody}.png`.
  - Unity 6000.7.1f1 integration (`Assets/Editor/UpgradePuranaduVerticalSlice.cs`, mirrored in `unity_src/`):
    - Fixed CS1061 (`OryonLocalJepaBrain.StepAllLocalAgents()`) and CS0136 (`matCol`/`capsule`), plus Unity fake-null `??` check on `AddComponent`.
    - Staged all 10 FBXs in `Assets/ThirdParty/OryonCast/`, exported 8 `512×512` iris PNGs in `Assets/ThirdParty/OryonCast/Textures/`, generated URP Lit + emissive materials, AnimatorControllers, and reusable prefabs for all 10 characters in `Assets/Prefabs/OryonCast/`.
    - Placed `Puranadu_Kuttan` (`Oryon_Sage`, `1.80m`), `Puranadu_Leela` (`Oryon_TechLead`, `1.66m`), `Puranadu_Meera` (`Oryon_Nova`, `1.70m`), `ORYON_Hero_V2` (`Oryon_Hero`, `1.76m`), and `ORYON_Bot_V2` (`Oryon_Bot`, `0.80m`) in `Assets/Scenes/Earth/Earth_Puranadu.unity` with legacy `PuranaduSceneTests` objects intact.
  - Unity batchmode checks:
    - `UpgradePuranaduVerticalSlice.Run` -> **exit 0** (`Kuttan=True Leela=True Meera=True Hero=True Bot=True`).
    - EditMode tests (`C:\OryonScratch\oryon_qa\edit_v3.xml`) -> **exit 0, `58/58` passed, `0` failed**.
    - PlayMode tests (`C:\OryonScratch\oryon_qa\play_v3.xml`) -> **exit 0, `21/21` passed, `0` failed**.
    - GPU screenshots inspected (`C:\OryonScratch\oryon_qa\unity_{cast_overview,hero_speaking,bot_closeup,sage_speaking}.png`): confirmed crisp anime iris textures, glossy `Oryon_Bot` visor, `viseme_aa` open-mouth delta (`0.0148m` Hero, `0.0155m` Kuttan/Sage) with visible dark oral cavity, ivory teeth arch, and pink tongue in URP Lit (`Cull Back`).
  - Re-verified Python gates: `ws_gate.py` -> **exit 0**; `brain_gate.py` -> **exit 0** (`82.0%`, `+0.2068`, `0.0029 vs 0.0061`); `run_character_scenarios.py` -> **13/13 PASS (exit 0)**.
  - Updated `ASSET_MANIFEST.md` (marked prior Quaternius humans `replaced`, logged all 10 original Blender-authored characters as `Project-owned original`).

## Honest limitations & remaining owner items
- **Procedural `bmesh` likeness limit:** All 10 characters are clean, distinct, original stylized 3D game characters with working anime eyes and seamless mouth movement, authored 100% procedurally in Blender Python — studio-sculpted AAA/feature-film likeness (micro-folds, strand cards, painted normal maps) from a single 2D concept sheet still benefits from a dedicated artist sculpt (e.g., ZBrush/VRoid) if desired for cinematic close-ups. Also, `Earth_Puranadu.unity` retains legacy background props (Christmas tree, crimson sports car, Quaternius mechs) so existing `PuranaduSceneTests` stay green, and `Sage`'s lower lip sits slightly tucked behind his beard rim.
- **`tests/test_api.py::test_api_health_and_state` exit stall** — All 8 HTTP endpoints return `200` instantaneously and `/health` alone exits cleanly; the hang occurs during process/TestClient teardown after the remaining endpoints (likely synchronous `httpx` / `AnyIO worker thread` / executor shutdown). Needs isolated fix.
- **Owner confirmation required before:** tagging `sarvam-submission d0c957f`; removing `D:\3d\client_secret_779633938526-*.json`; pushing to `main`; auditing remaining third-party asset licences before public release.
- **Remaining roadmap items:** live uLipSync calibration against English/Malayalam Sarvam audio clips; remaining silent `except` handlers (38 baseline, reduced in 5 files).

## Decisions and why
- Kept only real Blender/pipeline/animation/rigging/facial/QA/export/LOD skills from `EL4CTEO/blender-skills` and `arjun988/blender-skills` (excluded unrelated genre/style/world presets).
- Used planar dissolve instead of collapse/unsubdiv on `CoconutPalm` after visual PNG inspection caught shredded fronds and lacy artifacts.
- Replaced `Leela.glb` (actually a cyclops mech robot) with `Ped_Female.glb` (human) for `Puranadu_Leela`, and brought in unused `quaternius_cc0-female-character-1349.glb` for `Puranadu_Meera`.
- Left `hud/tsconfig.tsbuildinfo`, `native/oryon_world.dll`, `dist/`, `native/oryon_automate.dll`, and 3 pre-existing untracked scripts uncommitted in `C:\Assistant`, and left the 120 pre-existing dirty scene/material files uncommitted in `C:\OryonUnity`.
