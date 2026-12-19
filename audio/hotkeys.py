"""Cross-platform global hotkeys (Win32 RegisterHotKey, Linux X11, Wayland evdev/portal) and service setup."""

from __future__ import annotations

import glob
import os
import shutil
import subprocess
import urllib.request
from pathlib import Path
from typing import Any

from core.platform import get_platform_info, is_linux, is_windows, venv_python


ROOT_DIR = Path(__file__).resolve().parent.parent


def _post_core(path: str, host: str = "127.0.0.1", port: int = 8765) -> None:
    try:
        req = urllib.request.Request(f"http://{host}:{port}{path}", method="POST")
        urllib.request.urlopen(req, timeout=2)
    except Exception:
        pass


def install_systemd_user_service(enable: bool = True) -> dict[str, Any]:
    """Install or remove ~/.config/systemd/user/oryon.service and desktop autostart on Linux."""
    if is_windows():
        return {"status": "failed", "error": "Use Win32 Run registry via scripts/oryon_tray.py on Windows."}

    cfg_dir = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    unit_dir = cfg_dir / "systemd" / "user"
    unit_dir.mkdir(parents=True, exist_ok=True)
    unit_path = unit_dir / "oryon.service"

    run_script = ROOT_DIR / "scripts" / "run_oryon.sh"
    if not enable:
        if shutil.which("systemctl"):
            subprocess.run(["systemctl", "--user", "disable", "--now", "oryon.service"], capture_output=True, timeout=5)
        if unit_path.exists():
            unit_path.unlink()
        return {"status": "done", "removed": str(unit_path)}

    unit_text = f"""[Unit]
Description=ORYON Local-First Spatial AI Assistant
After=network.target dbus.service pipewire.service
Requires=dbus.service

[Service]
Type=simple
WorkingDirectory={ROOT_DIR}
ExecStart=/usr/bin/env bash {run_script} --headless
Environment=XDG_RUNTIME_DIR=/run/user/%U
Environment=DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/%U/bus
Restart=on-failure
RestartSec=5s

[Install]
WantedBy=default.target
"""
    unit_path.write_text(unit_text, encoding="utf-8")

    autostart_dir = cfg_dir / "autostart"
    autostart_dir.mkdir(parents=True, exist_ok=True)
    desktop_path = autostart_dir / "oryon.desktop"
    desktop_path.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=ORYON Assistant\n"
        f"Exec=/usr/bin/env bash {run_script}\n"
        "X-GNOME-Autostart-enabled=true\n"
        "Terminal=false\n",
        encoding="utf-8",
    )

    enabled_status = "unverified"
    if shutil.which("systemctl"):
        subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True, timeout=5)
        r = subprocess.run(["systemctl", "--user", "enable", "oryon.service"], capture_output=True, text=True, timeout=5)
        enabled_status = "done" if r.returncode == 0 else "unverified"

    return {
        "status": enabled_status,
        "unit_path": str(unit_path),
        "autostart_desktop": str(desktop_path),
        "python": str(venv_python(ROOT_DIR, "core")),
    }


def detect_hotkey_capability() -> dict[str, Any]:
    """Inspect active OS/session hotkey capabilities honestly."""
    if is_windows():
        return {"backend": "win32_register_hotkey", "global": True}

    info = get_platform_info()
    sess = info.get("session_type", "unknown")
    evdev_ok = False
    readable_devs: list[str] = []
    for dev in glob.glob("/dev/input/event*"):
        if os.access(dev, os.R_OK):
            readable_devs.append(dev)
    if readable_devs:
        try:
            import evdev  # noqa: F401

            evdev_ok = True
        except ImportError:
            evdev_ok = False

    portal_shortcuts = False
    if sess == "wayland" and shutil.which("gdbus"):
        chk = subprocess.run(
            [
                "gdbus",
                "introspect",
                "--session",
                "--dest=org.freedesktop.portal.Desktop",
                "--object-path=/org/freedesktop/portal/desktop",
            ],
            capture_output=True,
            text=True,
            timeout=3,
        )
        portal_shortcuts = "org.freedesktop.portal.GlobalShortcuts" in (chk.stdout or "")

    return {
        "session_type": sess,
        "evdev_ready": evdev_ok,
        "readable_input_devices": len(readable_devs),
        "wayland_global_shortcuts_portal": portal_shortcuts,
        "hud_local_hotkeys": True,
        "note": (
            "On Ubuntu GNOME Wayland, grant input group (`sudo usermod -aG input $USER` + relogin) for hardware evdev hotkeys "
            "or bind Ctrl+Space / Ctrl+Shift+X via GNOME Settings -> Keyboard -> Custom Shortcuts hitting Core API."
        ),
    }


def _run_linux_evdev_loop() -> None:
    try:
        import evdev
        from evdev import ecodes
    except ImportError:
        return

    devices = []
    for path in evdev.list_devices():
        try:
            d = evdev.InputDevice(path)
            caps = d.capabilities()
            if ecodes.EV_KEY in caps:
                keys = set(caps[ecodes.EV_KEY])
                if ecodes.KEY_SPACE in keys and (ecodes.KEY_LEFTCTRL in keys or ecodes.KEY_RIGHTCTRL in keys):
                    devices.append(d)
        except Exception:
            continue

    if not devices:
        print("[Hotkeys] No readable /dev/input keyboard device; use HUD hotkeys or GNOME custom shortcut.")
        return

    import select

    held: set[int] = set()
    fd_map = {d.fd: d for d in devices}
    print(f"[Hotkeys] Listening via evdev on {len(devices)} input device(s).")
    while True:
        r, _, _ = select.select(fd_map.values(), [], [], 1.0)
        for dev in r:
            for ev in dev.read():
                if ev.type != ecodes.EV_KEY:
                    continue
                if ev.value in (1, 2):
                    held.add(ev.code)
                elif ev.value == 0:
                    held.discard(ev.code)
                ctrl = ecodes.KEY_LEFTCTRL in held or ecodes.KEY_RIGHTCTRL in held
                shift = ecodes.KEY_LEFTSHIFT in held or ecodes.KEY_RIGHTSHIFT in held
                if ev.value == 1 and ctrl and ev.code == ecodes.KEY_SPACE:
                    _post_core("/api/ptt")
                elif ev.value == 1 and ctrl and shift and ev.code == ecodes.KEY_X:
                    _post_core("/api/kill_switch")


def run_global_hotkey_listener() -> None:
    """Run global hotkey listener matching active OS (Win32 / Linux evdev / X11)."""
    if is_windows():
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        user32.RegisterHotKey(None, 1, 0x0002, 0x20)
        user32.RegisterHotKey(None, 2, 0x0002 | 0x0004, 0x58)
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
            if msg.message == 0x0312:
                if msg.wParam == 1:
                    _post_core("/api/ptt")
                elif msg.wParam == 2:
                    _post_core("/api/kill_switch")
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        return

    if is_linux():
        _run_linux_evdev_loop()
