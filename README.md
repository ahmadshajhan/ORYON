# ORYON — Local-First Spatial Personal AI Assistant

ORYON is a local-first, bilingual (Malayalam & English) spatial AI assistant supporting **Linux (Ubuntu / Debian — Wayland & X11)** and **Windows 11 + NVIDIA GPU**.

## Quick Start (Windows 11)
1. Ensure `HF_TOKEN` is set in Windows User Environment Variables and accept gated model terms for:
   - [`ai4bharat/IndicF5`](https://huggingface.co/ai4bharat/IndicF5)
   - [`ai4bharat/indic-conformer-600m-multilingual`](https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual)
2. Run one-command setup:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1
   ```
3. Enroll your Malayalam & English voice clips & run diagnostics:
   ```powershell
   .venvs\core\Scripts\python.exe core\cli.py enroll-voice
   .venvs\core\Scripts\python.exe core\cli.py doctor
   ```
4. Launch ORYON (`oryon-core`, TTS/STT workers, HUD):
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\run_oryon.ps1
   ```

## Quick Start (Linux: Ubuntu / Debian Wayland or X11)
1. Export `HF_TOKEN` in your shell profile (`~/.bashrc` / secret keyring), then run:
   ```bash
   bash scripts/setup_linux.sh
   .venvs/core/bin/python core/cli.py doctor
   bash scripts/run_oryon.sh
   ```
2. Optional `systemd --user` service setup:
   ```bash
   .venvs/core/bin/python core/cli.py service status
   ```

## Gmail Automation Setup (Zero-Cost Desktop OAuth + Drafts-First Safety)
Read [docs/GMAIL_SETUP.md](docs/GMAIL_SETUP.md) or run the guided CLI flow:
```powershell
.venvs\core\Scripts\python.exe core\cli.py mail guide
.venvs\core\Scripts\python.exe core\cli.py mail auth
.venvs\core\Scripts\python.exe core\cli.py mail status
```
By default `config.yaml` sets `mail.mode: drafts` so the send tool is omitted at the MCP server layer and sensitive topics (`financial`, `legal`, `security_codes`, `medical`, spoofed headers, prompt injections) are strictly blocked (`L0`/`L1`/`L4`).

## Interactive Spaces & Demo Commands
- **Voice & HUD Phase 1**:
  - `Oryon, യൂട്യൂബ് തുറക്കൂ`
  - `Oryon, വാട്സ്ആപ്പ് തുറക്കൂ`
  - `Oryon, ഭൂമി കാണിക്കൂ`
  - `Oryon, show Saturn`
  - `Oryon, solve x squared minus 5x plus 6 equals zero`
  - `Oryon, plot the vectors (1, 2, 3) and (4, 0, -1)`
- **Mail Flow & Neural Lab Phase 2**:
  - `Oryon, പുതിയ മെയിലുകൾ ഉണ്ടോ?`
  - `Oryon, reply to the last mail from <person> saying I'll join at 4`
  - `Oryon, show mail flow`
  - `Oryon, open the neural lab`
  - `Oryon, add a hidden layer with eight neurons`
  - `Oryon, train on the spiral`
  - `Oryon, show gradients`
  - `Oryon, turn on privacy screen`

## Keyboard Shortcuts in HUD
- `Ctrl+K`: Command Palette (switch scenes, themes, toggles)
- `P`: Privacy Screen Blur
- `F`: Focus Mode (hide side panels)
- `G`: Spatial Hand/Head Gestures (`A` Air-Draw)
- `Esc`: Emergency Barge-In / Stop
