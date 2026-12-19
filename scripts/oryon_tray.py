"""ORYON System Tray, Cross-Platform Auto-Start, and Global Hotkeys."""

from __future__ import annotations

import sys
import threading
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from audio.hotkeys import install_systemd_user_service, run_global_hotkey_listener  # noqa: E402
from core.platform import is_windows, open_uri_or_path  # noqa: E402


def set_autostart(enabled: bool) -> dict[str, object]:
    if not is_windows():
        return install_systemd_user_service(enable=enabled)
    import winreg

    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    cmd = f'powershell -WindowStyle Hidden -ExecutionPolicy Bypass -File "{ROOT_DIR / "scripts" / "run_oryon.ps1"}"'
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as k:
        if enabled:
            winreg.SetValueEx(k, "ORYON", 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(k, "ORYON")
            except FileNotFoundError:
                pass
    return {"status": "done", "enabled": enabled}


def _post(path: str) -> None:
    try:
        req = urllib.request.Request(f"http://127.0.0.1:8765{path}", method="POST")
        urllib.request.urlopen(req, timeout=2)
    except Exception:
        pass


def run_hotkey_loop() -> None:
    run_global_hotkey_listener()


def run_tray() -> None:
    try:
        import pystray
        from PIL import Image, ImageDraw
    except ImportError:
        print("pystray/Pillow not installed; running global hotkeys only.")
        run_hotkey_loop()
        return

    img = Image.new("RGBA", (64, 64), (10, 8, 6, 255))
    d = ImageDraw.Draw(img)
    d.ellipse((6, 6, 58, 58), outline=(255, 107, 26, 255), width=4)
    d.ellipse((18, 18, 46, 46), outline=(255, 194, 71, 255), width=3)
    d.ellipse((28, 28, 36, 36), fill=(255, 107, 26, 255))

    threading.Thread(target=run_hotkey_loop, daemon=True).start()

    def open_hud(_icon, _item) -> None:
        open_uri_or_path("http://127.0.0.1:5173")

    def toggle_autostart_on(_icon, _item) -> None:
        set_autostart(True)

    def kill_all(_icon, _item) -> None:
        _post("/api/kill_switch")

    def quit_tray(icon, _item) -> None:
        icon.stop()

    autostart_label = "Enable Windows Auto-Start" if is_windows() else "Enable systemd User Auto-Start"
    menu = pystray.Menu(
        pystray.MenuItem("Open HUD", open_hud, default=True),
        pystray.MenuItem("Emergency Stop (Ctrl+Shift+X)", kill_all),
        pystray.MenuItem(autostart_label, toggle_autostart_on),
        pystray.MenuItem("Quit Tray", quit_tray),
    )
    pystray.Icon("ORYON", img, "ORYON Assistant", menu).run()


if __name__ == "__main__":
    if "--enable-autostart" in sys.argv:
        set_autostart(True)
        print("ORYON auto-start enabled in HKCU Run.")
    elif "--disable-autostart" in sys.argv:
        set_autostart(False)
        print("ORYON auto-start disabled.")
    else:
        run_tray()
