# P10 Platform Audit & Linux Port Plan

Captured on: `2026-12-19` via `core\cli.py doctor`, `nvidia-smi`, PowerShell OS queries, `wsl.exe`, and `git grep`.

## 1. Host Environment Audit (Current Machine vs Phase 2 Target)

| Telemetry Field | Detected Value (Current Workspace Host) | Notes / Linux Target Action |
|---|---|---|
| Operating System | **Microsoft Windows 11 Home 64-bit (`10.0.26300`)** | **Mismatch:** Phase 2 requests Linux (`X11`/`Wayland`); no Linux desktop distro is present (`wsl.exe -l -v` shows only stopped `docker-desktop`). |
| Desktop / Session Type | N/A (Windows Desktop; `$XDG_SESSION_TYPE` unset) | Ask user for target Linux distro & `$XDG_SESSION_TYPE` (`x11` or `wayland`). |
| GPU & VRAM | `NVIDIA GeForce RTX 5050 Laptop GPU` (`8151 MiB`, `sm_120`) | Blackwell architecture confirmed. |
| NVIDIA Driver / CUDA | Driver `592.15`, CUDA `13.1` (Windows WDDM) | On Linux, Blackwell RTX 5050 requires **R570/R575+** (recommended **R580+ `-open`** open kernel modules + `nvidia-firmware` GSP firmware). |
| PyTorch CUDA | `torch==2.11.0+cu128` (`archs=['sm_75','sm_80','sm_86','sm_90','sm_100','sm_120']`) | Same `cu128` index applies on Linux `x86_64`. |
| Audio Stack | Windows Audio (`sounddevice` 10 input(s), default `[1, 3]`) | On Linux, use PipeWire (`pipewire-pulse` / ALSA) or PulseAudio via `sounddevice` + `libportaudio2` + `pw-top`/`pactl` detection. |
| Camera | `Integrated Camera` | On Linux, enumerate `/dev/video*` (`v4l2-ctl --list-devices`) and WebRTC in browser. |
| Browser | Edge (`MSEdgeHTM`) / Chromium (verified HUD on Windows) | On Linux, launch via `xdg-open` / default Chromium/Firefox desktop handler. |
| Ollama & FFmpeg | `ollama 0.40.24`, `ffmpeg 9.1` | On Linux, resolve system `/usr/bin/ollama`, `/usr/bin/ffmpeg` via `shutil.which`. |

## 2. `oryon doctor` Baseline Output (`2026-12-19`)

- **PASS (6/13):** `PyTorch CUDA sm_120` (`matmul_sum=5857.99`), `FFmpeg 9.1`, `HF_TOKEN` (`user=wincode`), `Ollama CLI 0.40.24`, `Microphone` (`10 input(s)`), `Camera` (`Integrated Camera`).
- **Offline (7/13 — expected while daemons stopped):** `Ollama GPU (ollama ps)` empty, Core API `:8765`, IndicF5 `:8771`, Qwen3-TTS `:8772`, STT `:8773`, LiteLLM `:4000`, HUD `:5173`.

## 3. Repository Windows-Only Code Inventory & Linux Port Plan

| Module / Script | Windows-Specific Code Found | Cross-Platform / Linux Implementation Plan |
|---|---|---|
| [core/config.py](file:///D:/Assistant/core/config.py) | `winreg` `HKCU\Environment` lookup for `HF_TOKEN` | Keep guarded `os.name == "nt"` fallback; add **Secret Service (`keyring` / `libsecret`)** + env var lookup on Linux. |
| [tools/windows_apps.py](file:///D:/Assistant/tools/windows_apps.py) -> new `tools/desktop_apps.py` + OS backend | `Get-StartApps`, `.lnk`, `shell:AppsFolder`, `os.startfile`, `cmd /c start`, `pywinauto`, `win32con`, `win32gui`, `ctypes.windll.user32` | Discover `/usr/share/applications`, `~/.local/share/applications`, `/var/lib/flatpak/exports/share/applications`, `/var/lib/snapd/desktop/applications`; launch via `gio launch` / `gtk-launch`; **X11**: `xdotool`/`wmctrl`; **Wayland**: `org.freedesktop.portal.RemoteDesktop` / compositor IPC (`kdotool`/`gdbus`/Hyprland/Sway) with honest `done` / `unverified` / `failed` reporting (never fabricate success). |
| [tools/web_media.py](file:///D:/Assistant/tools/web_media.py) & [tools/builtin_tools.py](file:///D:/Assistant/tools/builtin_tools.py) | `os.startfile(...)` | Extract shared `open_uri_or_path()` helper using `xdg-open` / `gio open` on Linux and `os.startfile` on Windows; check ELF execute bits on Linux in `file_open`. |
| [tools/system_tools.py](file:///D:/Assistant/tools/system_tools.py) | `ctypes.windll.user32.keybd_event`, `WmiMonitorBrightnessMethods` PowerShell, `PIL.ImageGrab` | **Linux Audio/Media**: `pactl` / `wpctl` / `playerctl` (`xdotool`/`ydotool` fallback); **Brightness**: `brightnessctl` / `/sys/class/backlight/*` / `ddcutil`; **Screenshot**: `grim` (wlroots) / `org.freedesktop.portal.Screenshot` / `gnome-screenshot` / `spectacle` / `scrot`; **Notifications**: `notify-send` / D-Bus `org.freedesktop.Notifications`. |
| [tts/router.py](file:///D:/Assistant/tts/router.py) & [tts/indicf5_worker.py](file:///D:/Assistant/tts/indicf5_worker.py) | `_windows_sapi_fallback` (`System.Speech` PowerShell), `ffmpeg.exe` lookup | Add Linux fallback (`spd-say` / `espeak-ng`) when voice workers are offline; check `shutil.which("ffmpeg")` cross-platform. |
| [scripts/oryon_tray.py](file:///D:/Assistant/scripts/oryon_tray.py) | `winreg` Run autostart, Win32 `RegisterHotKey`, `os.startfile` | Write `~/.config/systemd/user/oryon.service` + desktop entry; **Global Hotkeys**: **X11** `python-xlib`/keybinder, **Wayland** `org.freedesktop.portal.GlobalShortcuts` + optional `evdev` reader (requires `input` group) + HUD Ctrl+Space / Ctrl+Shift+X fallback. |
| [scripts/doctor.py](file:///D:/Assistant/scripts/doctor.py) & [scripts/benchmark_llm.py](file:///D:/Assistant/scripts/benchmark_llm.py) | `ollama.exe`, `ffmpeg.exe`, `Get-PnpDevice` Camera | Add Linux checks (`nvidia-smi` driver >=570 open module notice, `XDG_SESSION_TYPE`, `PipeWire`/`PulseAudio`, `/dev/video*`, `/usr/bin/ollama`, `xdg-desktop-portal`, `xdotool`/`ydotool`/`gio`). |
| [pyproject.toml](file:///D:/Assistant/pyproject.toml) & setup/launch scripts | `.ps1` scripts only (`setup_windows.ps1`, `run_oryon.ps1`, `start_litellm.ps1`) | Add `scripts/setup_linux.sh`, `scripts/run_oryon.sh`, `scripts/start_litellm.sh`, and systemd `--user` unit templates; move `pywin32`/`pywinauto` under `sys_platform == 'win32'` markers and `keyring` / X11/evdev optional extras on Linux. |

## 4. Next Steps Blocked Pending User Confirmation

1. Confirm whether to build **cross-platform Linux + Windows** (keeping Phase 1 functional on this Windows 11 laptop while implementing all Linux modules, `scripts/setup_linux.sh`, and Phase 2 features P11–P17, noting live Linux X11/Wayland verification cannot execute directly inside this Windows host) or await connection to your target Linux environment.
2. Provide target Linux distro + `$XDG_SESSION_TYPE` (`x11` or `wayland`), plus Gmail test setup preference.
