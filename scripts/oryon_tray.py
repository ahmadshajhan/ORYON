"""ORYON Windows System Tray, Auto-Start Registration, and Global Hotkeys (Ctrl+Space & Ctrl+Shift+X)."""

from __future__ import annotations

import os
import sys
import threading
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent


def set_autostart(enabled: bool) -> None:
    if os.name != "nt":
        return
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


def _post(path: str) -> None:
    try:
        req = urllib.request.Request(f"http://127.0.0.1:8765{path}", method="POST")
        urllib.request.urlopen(req, timeout=2)
    except Exception:
        pass


def run_hotkey_loop() -> None:
    """Register Win32 global hotkeys: Ctrl+Space (barge-in/PTT) and Ctrl+Shift+X (kill switch)."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    MOD_CONTROL = 0x0002
    MOD_SHIFT = 0x0004
    VK_SPACE = 0x20
    VK_X = 0x58

    user32.RegisterHotKey(None, 1, MOD_CONTROL, VK_SPACE)
    user32.RegisterHotKey(None, 2, MOD_CONTROL | MOD_SHIFT, VK_X)

    msg = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
        if msg.message == 0x0312:  # WM_HOTKEY
            if msg.wParam == 1:
                _post("/api/ptt")
            elif msg.wParam == 2:
                _post("/api/kill_switch")
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))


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
        os.startfile("http://127.0.0.1:5173")

    def toggle_autostart_on(_icon, _item) -> None:
        set_autostart(True)

    def kill_all(_icon, _item) -> None:
        _post("/api/kill_switch")

    def quit_tray(icon, _item) -> None:
        icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem("Open ORYON HUD", open_hud, default=True),
        pystray.MenuItem("Emergency Stop (Ctrl+Shift+X)", kill_all),
        pystray.MenuItem("Enable Windows Auto-Start", toggle_autostart_on),
        pystray.MenuItem("Quit Tray", quit_tray),
    )
    pystray.Icon("ORYON", img, "ORYON AI Assistant", menu).run()


if __name__ == "__main__":
    if "--enable-autostart" in sys.argv:
        set_autostart(True)
        print("ORYON auto-start enabled in HKCU Run.")
    elif "--disable-autostart" in sys.argv:
        set_autostart(False)
        print("ORYON auto-start disabled.")
    else:
        run_tray()
