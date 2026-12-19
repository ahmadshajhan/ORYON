# ORYON Architecture (Phase 1 + Phase 2)

ORYON is a local-first, bilingual (Malayalam + English) spatial AI assistant supporting both **Linux** (`Ubuntu / Debian — Wayland (GNOME)` + `X11` fallback via `core/platform.py` & `scripts/*_linux.sh`) and **Windows 11** (`RTX 5050 Laptop GPU`, `sm_120`).

```
+-------------------------------------------------------------------------------+
| Spatial HUD (Vite + React + 3D Scenes + Hand/Face Vision Landmarks)           |
| - Themes: FORGE | VIRIDIAN | CRIMSON | CONTRAST (0 deg-165 deg + >310 deg)    |
| - Scenes: Core | Earth | Solar | Model | Math | Neural | Mail | Telemetry ... |
| - Controls: Boot Overlay, Ambient Watch, Ctrl+K Palette, Privacy Screen Blur  |
+--------------------------------------+----------------------------------------+
                                       | WebSocket + HTTP (/api/*, /ws)
+--------------------------------------v----------------------------------------+
| oryon-core (FastAPI + asyncio, .venvs/core, :8765)                            |
| - UI Privacy Gate (core/privacy.py): scrubs internal/vendor terms outside dev |
| - Cross-Platform OS Adapter (core/platform.py): Linux XDG/PipeWire & Win32    |
| - Mail Pipeline (L0-L4 Policy + Isolated Zero-Tool Reader/Drafter + Watcher)  |
| - Neural Lab Bridge (neural/engine_bridge.py) & Advisory Triage Net           |
| - Tiered Safety Gate (Tier 0 Read / Tier 1 UI / Tier 2 Confirm / Tier 3 Block)|
+-------+---------------+---------------+---------------+-----------------------+
        |               |               |               |
   [Ollama]       [IndicF5 TTS]   [Qwen3-TTS]     [oryon-mail-mcp]
   :11434         :8771 (ML)     :8772 (EN+Kokoro) Local stdio MCP (mcp==2.4.0)
                                                  OAuth Desktop PKCE + Secret Svc
```

## Key Phase 2 Additions
1. **Cross-Platform Layer (`core/platform.py`, `scripts/setup_linux.sh`, `audio/hotkeys.py`)**:
   - Detects Windows vs Linux (`Wayland` vs `X11`, `PipeWire` vs `PulseAudio`, `Secret Service` keyring with `chmod 0o600` encrypted fallback).
   - `.desktop` / Flatpak / Snap launcher discovery and `systemd --user` service units.
2. **UI Privacy & Spatial Refresh (`core/privacy.py`, `hud/src/components/Overlays.tsx`)**:
   - Strips model/vendor/library/runtime strings from HUD state outside `dev_mode: true`, enforced by `tests/test_privacy_strings.py`.
   - Offline `@fontsource` fonts + `Noto Sans Malayalam`, adaptive GPU/VRAM Performance Governor, `Privacy Screen` blur mode, vertical/ultrawide CSS, high-contrast theme.
3. **Zero-Cost Safe Mail Automation (`mail/`, `oryon-mail-mcp`)**:
   - Desktop PKCE OAuth (`127.0.0.1` loopback), host-local stdio MCP (`drafts` mode hard-omits `mail_send_draft` tool).
   - `users.history.list` incremental watcher, SPF/DKIM/DMARC & `Reply-To` mismatch checks, prompt-injection quarantine (`L4`), `BM25` local bilingual style index, L3 configurable cancel window, and adversarial security tests.
4. **Interactive 3D Neural Lab & Mail Flow Graph (`hud/src/neural/`, `hud/src/scenes/`, `neural/`)**:
   - Real `Float32Array` DAG MLP training in a Web Worker (Adam/SGD, MSE/Cross-Entropy, finite-difference gradient checker, sparse topological masks, 5k/50k sparse benchmark) plus standalone PyTorch `.py` script exporter and strictly grounded `Explain` mode.
   - 3D Mail Flow Graph with animated category->stage->autonomy pulses, Tier-2 confirmed `mail_rules.yaml` rewiring, and optional local advisory `TriageNet` inspectable inside Neural Lab.
