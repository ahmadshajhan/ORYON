# ORYON — BUGS & Verification Checklist

Tracked on git branch **`fix/oryon-phases`** (backup snapshot on `backup/pre-phase1-wip` @ `c32b554`).

Allowed statuses: `open` | `fixed and verified` | `not verified` | `blocked`

| ID | Phase | Severity | Status | Issue & Root Cause | Verification / Evidence |
|---|---|---|---|---|---|
| B-01 | Rules | High | fixed and verified | No safety git branch/backup; 36 modified + 20 untracked items on `master`. | Created `backup/pre-phase1-wip` (`c32b554`) and switched to `fix/oryon-phases`. |
| B-02 | P1 | Critical | fixed and verified | Edge WebGL not pinned to NVIDIA RTX 5050 dGPU (`UserGpuPreferences` empty on Optimus laptop). | Pinned `msedge.exe`, `ORYON_Native.exe`, and `ORYON_Robotics.exe` to `GpuPreference=2;`. Real Edge CDP proof (`task-5284`): `ANGLE (NVIDIA, NVIDIA GeForce RTX 5050 Laptop GPU (0x00002D98) Direct3D11 vs_5_0 ps_5_0, D3D11)`, `isDedicatedGpu=true`, `nvidia-smi` `52%` / `3593 MiB`, `171–177 FPS` (`0.6s` rolling `minFps=39`, `5s` rAF `avg=161`, single-frame dip `min=24`), screenshot `edge_phase1_proof.png`. |
| B-03 | P1 | Critical | not verified | No `ORYON` autostart key in `HKCU\...\Run`; cold reboot requires manual launch & needs `<15s` ready-to-listen proof. | `HKCU\...\Run\ORYON` enabled and `startup.log` timing added; cold Core boot measured `1988 ms` (`task-5284`) and STT CUDA ready `<4s` (`task-5228`). **Real Windows reboot `<15s` timing not verified until user reboots and checks `C:\Assistant\data\startup.log` for `READY_TO_LISTEN_SEC`.** |
| B-04 | P1 | High | fixed and verified | RAM hit `0.94 GB` free and `llama-server` crashed (`0xc0000409`) under `qwen3_worker` + `llama-server` + Edge. | `qwen3_worker` disabled (`start_qwen3_worker: false`), EN TTS switched to zero-RAM `sapi-direct`, `num_ctx: 3072`, `httpx.Timeout(3,18,5,3)`, `try/except` crash recovery; verified `3.67 GB / 15.73 GB` free with Core + Edge active (`task-5284`) and `50 passed in 20.17s` (`task-5238`). |
| B-05 | P1 | Medium | fixed and verified | `HudPanels.tsx` masks `SLEEP` as `"LIVE"`; missing explicit `LOADING`, `DOING`, `ERROR` states + plain-English reason. | Added 8-state machine (`LOADING`, `SLEEP`, `LISTENING`, `THINKING`, `DOING`, `SPEAKING`, `FOLLOW_UP`, `ERROR`) + `status_detail` + `/api/health/doctor` plain-English `errors[]` + `GpuPerfProbe.tsx` live FPS pill. Verified `SLEEP` (`Ready (text mode; microphone paused)`) in Edge screenshot `edge_phase1_proof.png`, `LOADING`→`LISTENING` in browser subagent `final_step_6.png`, and `tests/test_phase1_startup_state.py` (`50 passed`). |
| B-06 | P1 | Medium | not verified | `data/voices/user_en.txt` holds Malayalam transcript (mismatch with English TTS reference name). | Verified `user_en.wav` contains Malayalam speech (faster-whisper `small.en` `avg_logprob=-1.45` gibberish); left untouched & kept `english_engine: sapi` honestly. **English voice cloning not verified until user records a clean English sample.** |
| B-07 | P1 | Low | fixed and verified | Bare `python` on PATH is 3.14 (venvs use 3.12); `3D` assets live at `D:\3d` (not `C:\Assistant\3D`). | Launcher scripts and tests invoke explicit `.venvs\core\Scripts\python.exe` (3.12); verified `C:\Assistant\tests` runs cleanly (`50 passed in 20.17s`). Note minor `GET /favicon.ico 404` logged (`/oryon.ico` returns 200) — left for Phase 3/6 polish. |
| B-08 | P2 | Critical | open | Command understanding relies on hard-coded substring `if`s; no general free-form + multi-step planner. | Planned for Phase 2. |
| B-09 | P2 | High | open | HUD doesn't show explicit `"Heard"` + `"Plan"` preview before executing actions. | Planned for Phase 2. |
| B-10 | P2 | High | open | Hallucinated confirmation observed in DB (`#696: "time the coconut to drink"`). | Planned for Phase 2. |
| B-11 | P2 | High | open | Missing 10-phrasings-per-command test set (`>=90%` required). | Planned for Phase 2. |
| B-12 | P3 | Critical | open | 8 static 3D placement/collider overlaps (`Windmill↔OpenBarn`, `Barn↔EastFarm`, `OpenBarn↔WestFarm`, `SmallBarn↔EastFarm`, `CarL↔Palm2`, `RocksR↔Lake`, `Palm6↔WestFarm`, `EquipDesk↔Bookcase`). | Planned for Phase 3. |
| B-13 | P3 | High | open | 84/140 `D:\3d` GLBs unreferenced in scene; 13 unused copies; 3 `(1)` duplicates; 16 huge dims; 3 tiny (`popcorn-125` `[0,0,0]`); 40 sunk local pivots. | Planned for Phase 3. |
| B-14 | P3 | High | open | Space sits at `y=22m` with abrupt ground hide instead of smooth blue→black orbital climb above Earth. | Planned for Phase 3. |
| B-15 | P4 | Critical | open | `main_char.glb` has `0` baked animations — hands/feet cannot grip palm trunk or physically grasp coconuts. | Planned for Phase 4. |
| B-16 | P4 | High | open | Actions lack unified Gym-style contract (`precondition / step / success / failure / reset`) & generic walk-face-touch API. | Planned for Phase 4. |
| B-17 | P4 | Medium | open | `oryon_world.dll` and Three.js `STATIC_COLLIDERS` use separate hard-coded coordinate tables. | Planned for Phase 4. |
| B-18 | P5 | Critical | open | No C++ Win32 / UI Automation / `SendInput` engine yet (Python-only `EnumWindows` / `os.startfile`). | Planned for Phase 5 (MinGW `g++` + `uiautomation.h` ready). |
| B-19 | P5 | High | open | Missing required Phase 5 workflows (UIA click/type, Explorer copy/paste+confirm, best-link search, Wikipedia, YouTube non-ad/non-Short, Copilot, Lenovo Vantage scan, `winget`/Store confirm, VS Code folder/write/run). | Planned for Phase 5. |
| B-20 | P5 | High | blocked | Gmail OAuth missing (`client_secret.json` / `token.json` absent) & `WhatsApp` Desktop not installed on this PC. | Needs user to add OAuth JSON & install WhatsApp from Microsoft Store. |
| B-21 | P5 | Medium | open | `Ctrl+Shift+X` only cancels core speech/turn; not yet wired to abort C++ UIA/mouse/keyboard engine. | Planned for Phase 5. |
| B-22 | P6 | Medium | open | Missing `TEST_REPORT.md` and installable Windows package + complete README. | Planned for Phase 6. |
