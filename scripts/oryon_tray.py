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
        headers = {}
        tok_file = ROOT_DIR / "data" / ".session_token"
        if tok_file.exists():
            headers["X-Oryon-Token"] = tok_file.read_text(encoding="utf-8").strip()
        req = urllib.request.Request(f"http://127.0.0.1:8765{path}", method="POST", headers=headers)
        urllib.request.urlopen(req, timeout=2)
    except Exception as exc:
        print(f"[tray] POST {path} failed: {exc}", file=sys.stderr)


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

    img = Image.new("RGBA", (64, 64), (8, 12, 22, 255))
    d = ImageDraw.Draw(img)
    d.ellipse((6, 6, 58, 58), outline=(56, 189, 248, 255), width=4)
    d.ellipse((18, 18, 46, 46), outline=(224, 242, 254, 220), width=3)
    d.ellipse((27, 27, 37, 37), fill=(14, 165, 233, 255))

    threading.Thread(target=run_hotkey_loop, daemon=True).start()

    def open_hud(_icon, _item) -> None:
        hud_url = "http://127.0.0.1:8765" if (ROOT_DIR / "hud" / "dist" / "index.html").is_file() else "http://127.0.0.1:5173"
        if is_windows():
            import shutil
            import subprocess
            edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
            exe = edge if Path(edge).exists() else (shutil.which("msedge") or shutil.which("chrome"))
            if exe:
                subprocess.Popen(
                    [exe, f"--app={hud_url}", "--window-size=1440,860", "--window-position=40,20", "--autoplay-policy=no-user-gesture-required"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return
        open_uri_or_path(hud_url)

    def toggle_autostart_on(_icon, _item) -> None:
        set_autostart(True)

    def kill_all(_icon, _item) -> None:
        _post("/api/kill_switch")

    def quit_all(icon, _item) -> None:
        _post("/api/shutdown")
        icon.stop()

    autostart_label = "Enable Windows Auto-Start" if is_windows() else "Enable systemd User Auto-Start"
    menu = pystray.Menu(
        pystray.MenuItem("Open HUD", open_hud, default=True),
        pystray.MenuItem("Emergency Stop (Ctrl+Shift+X)", kill_all),
        pystray.MenuItem(autostart_label, toggle_autostart_on),
        pystray.MenuItem("Quit ORYON (Stop All)", quit_all),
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
