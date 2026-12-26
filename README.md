# ORYON — Local-First Bilingual 3D AI Desktop Assistant

ORYON combines a cinematic real-time 3D world (forest village, Kerala coconut palms, lake, farms, rocket pad, and orbital Space Station above Earth at `y = 140 m`) with local bilingual AI understanding (English + Malayalam), voice interaction, and a **native C++ Win32 / Windows UI Automation / `SendInput` automation engine**.

- **Verification matrix & metrics:** [TEST_REPORT.md](TEST_REPORT.md)
- **Bug & status checklist:** [BUGS.md](BUGS.md)
- **Complete 140-GLB `D:\3d` audit:** [D3D_ASSET_AUDIT.md](D3D_ASSET_AUDIT.md)

---

## Requirements (Windows 11)
- Windows 11 laptop with dedicated NVIDIA GPU (tested on `RTX 5050 Laptop GPU`, `8 GB` VRAM, `16 GB` RAM)
- Microsoft Edge (pinned automatically to dGPU via `HKCU\Software\Microsoft\DirectX\UserGpuPreferences`)
- Python **3.12** venvs under `.venvs/` (`core`, `stt`, `tts-indicf5`) — note bare `python` on PATH may be 3.14, always invoke `.venvs\core\Scripts\python.exe`
- MinGW `g++` (only needed if rebuilding C++ DLLs — prebuilt static DLLs are included!)
- Local [Ollama](https://ollama.com/) with `gemma4:e2b` pulled
- Optional: 3D source library at `D:\3d` (`140` `.glb` files; `69` optimized assets are already under `hud/public/models/d3d/`)

---

## Quick Start & Packaging

### Run Directly
Double-click the **`ORYON`** Desktop shortcut (or run):
```powershell
powershell -ExecutionPolicy Bypass -File "C:\Assistant\scripts\run_oryon.ps1"
```
Boot progress & plain-English startup errors are logged to `C:\Assistant\data\startup.log`.

### Install from Package (`dist\ORYON-Windows-Setup.zip`)
1. Unzip `ORYON-Windows-Setup.zip` to a permanent folder (default `C:\Assistant`).
2. Run **`Install_ORYON.bat`** (or `scripts\install_oryon.ps1`).
   - Pins Edge / ORYON to the dedicated GPU (`GpuPreference=2;`)
   - Builds `native\oryon_world.dll` & `native\oryon_automate.dll` if missing
   - Creates **one** Desktop shortcut (`ORYON.lnk`) + Start Menu shortcut
   - Optionally enables Windows login autostart (`-EnableAutostart`)
3. Uninstall shortcuts & autostart anytime via **`scripts\uninstall_oryon.ps1`**.

### Rebuild C++ DLLs, HUD & Package
```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_cpp.ps1
cd hud && npm run build && cd ..
powershell -ExecutionPolicy Bypass -File scripts\package_windows.ps1
```

### Run Tests (Isolated DB + Dry-Run Safe)
```powershell
$env:ORYON_DB_PATH = "$env:TEMP\oryon_test.db"
$env:ORYON_AUTOMATION_DRY_RUN = "1"
$env:ORYON_ENABLE_MIC = "0"
.venvs\core\Scripts\python.exe -m pytest -q
```

---

## Supported Commands (Voice or Text Box)

You can speak naturally in **English, Manglish, or Malayalam** — or type directly into the bottom **`Ask ORYON (Malayalam / English)...`** text box. The **`HEARD` + `PLAN`** banner always shows what ORYON heard and every step before acting.

### 3D World & Character
- `go to space` / `take me to the sky` / `സ്പേസിലോട്ട് പോകാം` — rocket ascent to orbital station at `y = 140 m` above Earth
- `come down` / `return to earth` / `ഭൂമിയിലേക്ക് തിരിച്ച് വരൂ` — returns safely to village from any height
- `enter space station` / `observe the moon with telescope`
- `climb the coconut tree` / `drop coconuts` / `pick a coconut` / `തെങ്ങിൽ കയറി തേങ്ങ ഇടൂ`
- `walk to the windmill` / `touch the christmas tree` / `go to the barn` (works for any object in `worldLayout.ts`)
- `go fishing` / `sit on the chair` / `stand up` / `drive the car` / `dig` / `plant a tree`
- `put the axe back and stand still` / `open door` / `snow` / `rain` / `night mode` / `sunset mode` / `day mode`
- Multi-step: `go to the coconut tree, climb it and pick a coconut`

### Windows Desktop & Developer Control (C++ Win32 + UI Automation + `SendInput`)
- `open [any installed app]` — runtime `Get-StartApps` discovery (incl. Microsoft Store apps; honestly says if not installed)
- `open YouTube and play [query]` / `play the first video on YouTube` (skips Shorts, ads, `<60 s` clips)
- `search [topic] on Wikipedia` — resolves exact canonical article via OpenSearch
- `search [query]` — skips ads, opens best authoritative link with rationale
- `open VS Code, write this code print(42) and run it` / `create a folder called demo and open it in VS Code`
- `ask Copilot [question]` / `open Lenovo Vantage and run a scan`
- `install [app] from Microsoft Store` (requires confirmation before `winget install`)
- `check my GPU workload` / `battery status` / `what time is it` / `take a screenshot` / `volume up` / `volume down` / `mute`
- `send an email to ...` / `send a WhatsApp message to ...` (requires confirmation; see setup notes below)

### Languages & Identity
- `who made you` / `ആരാണ് നിന്നെ ഉണ്ടാക്കിയത്?` → Ahmad
- `speak in English` / `speak in Malayalam` / `auto language`

---

## Safety & Emergency Controls
- **`Ctrl+Shift+X`** (global hotkey) or saying **`stop` / `cancel` / `നിർത്തൂ`**: immediately halts speech, cancels active multi-step plans, and triggers the native C++ atomic abort flag (`oa_abort()`).
- **Mandatory confirmations** before sending emails/messages, overwriting files, or installing apps (`winget`/Store).
- **Dry-run mode:** set `ORYON_AUTOMATION_DRY_RUN=1` to test workflows safely without live cursor/keystrokes.
- **Audit log:** every automation action is recorded in `data\automation_audit.jsonl` with passwords/tokens redacted.
- **No UAC bypass:** admin prompts are never bypassed.

---

## Optional Setup Notes (Honest Blockers)
- **Gmail OAuth:** place Desktop OAuth credentials at `data\mail\client_secret.json` and run `.venvs\core\Scripts\python.exe core\cli.py mail auth`.
- **WhatsApp Desktop:** install from Microsoft Store if you want WhatsApp automation.
- **English Voice Clone:** `data\voices\user_en.wav` currently contains Malayalam speech; English TTS uses `sapi-direct` until you record a clean English clip.
- **Skeletal Hero Rig (`B-15`):** `main_char.glb` (`pixellabs-glb-3347.glb`) is unrigged (`skins=0, anims=[]`). Rig it in Blender/Mixamo or switch to `george` / `leela` / `robot` (`skins=1`) for true finger/foot grip animation.
- **HUD Shortcuts:** `Ctrl+K` (Command Palette), `P` (Privacy Blur), `F` (Focus Mode), `G` (Hand Gestures), `Esc` (Stop).
