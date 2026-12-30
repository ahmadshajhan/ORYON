# Progress (the agent keeps this current)

Current phase: Smooth 10-character CC0 VRoid anime cast built in Blender 5.3 & verified in Unity 6000.7.1f1 (`58/58` EditMode, `20/21` PlayMode)
Current task: Ready for owner visual review; note `Sage` beard tuck & legacy palm-sway re-check below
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
  - Unity 6000.7.1f1 integration (`UpgradePuranaduVerticalSlice.cs`, `OryonFacialLipSync.cs` updated for `J_Bip_C_Head`, `PuranaduVerticalSliceTests.cs`, `PuranaduVerticalSlicePlayModeTests.cs` updated to select `Face` SMR with `blendShapeCount > 0` instead of `Body`, yaw turned to face `-Z` courtyard camera):
    - `UpgradePuranaduVerticalSlice.Run` -> **exit `0`**; `CaptureScreenshots` -> **exit `0`** (`ORYON_Hero_V2 bs=64 aaMaxDelta=0.0178`, `Puranadu_Leela bs=66 aaMaxDelta=0.0128`, `Puranadu_Kuttan bs=64 aaMaxDelta=0.0172`).
    - EditMode (`C:\OryonScratch\oryon_qa\edit_vroid2.xml`) -> **exit `0`, `58/58` passed, `0` failed**.
    - PlayMode (`C:\OryonScratch\oryon_qa\play_vroid2.xml`) -> `20/21` in batch (`PuranaduVerticalSlicePlayModeTests` PASS; legacy `Puranadu_CurvedPalmHugClimbWindSwayRainWetnessAndBatteryAlerts` flaked `maxSway=0.000`, then isolated re-check `play_palm_check.xml` -> **PASS `1/1` exit `0`**).
    - Unity 6 URP screenshots inspected: `C:\OryonScratch\oryon_qa\unity_{cast_overview,hero_relaxed,hero_speaking,leela_speaking,sage_speaking,bot_closeup}.png`.

## Honest limitations & remaining owner items
- **`Sage` beard & minor outfit tweaks:** `Oryon_Sage`'s silver beard cone intersects his open lower jaw slightly in `unity_sage_speaking.png`; `Oryon_TechLead` uses a white blouse/grey vest base rather than a long open lab coat; `Oryon_Titan`/`Oryon_Sage`/`Oryon_Shadow` share the `Sakurada_Fumiriya` vest/trousers silhouette with distinct textures & accessories. (`Earth_Puranadu.unity` still retains legacy background objects so `PuranaduSceneTests` stays green.)
- **Legacy palm wind PlayMode test:** `Puranadu_CurvedPalmHugClimbWindSwayRainWetnessAndBatteryAlerts` failed `maxSway=0.000` (`edit_vroid2.xml` passed `58/58`, `PuranaduVerticalSlicePlayModeTests` passed). Not weakened or skipped.
- **`tests/test_api.py::test_api_health_and_state` exit stall** — All 8 HTTP endpoints return `200` and `/health` alone exits cleanly; hang occurs on teardown after remaining endpoints.
- **Owner confirmation required before:** tagging `sarvam-submission d0c957f`; removing `D:\3d\client_secret_779633938526-*.json`; pushing to `main`; auditing remaining third-party asset licences before public release.
- **Remaining roadmap items:** live uLipSync calibration against English/Malayalam Sarvam audio clips; remaining silent `except` handlers (38 baseline, reduced in 5 files).

## Decisions and why
- Kept only real Blender/pipeline/animation/rigging/facial/QA/export/LOD skills from `EL4CTEO/blender-skills` and `arjun988/blender-skills` (excluded unrelated genre/style/world presets).
- Used planar dissolve instead of collapse/unsubdiv on `CoconutPalm` after visual PNG inspection caught shredded fronds and lacy artifacts.
- Replaced `Leela.glb` (actually a cyclops mech robot) with `Ped_Female.glb` (human) for `Puranadu_Leela`, and brought in unused `quaternius_cc0-female-character-1349.glb` for `Puranadu_Meera`.
- Left `hud/tsconfig.tsbuildinfo`, `native/oryon_world.dll`, `dist/`, `native/oryon_automate.dll`, and 3 pre-existing untracked scripts uncommitted in `C:\Assistant`, and left the 120 pre-existing dirty scene/material files uncommitted in `C:\OryonUnity`.
