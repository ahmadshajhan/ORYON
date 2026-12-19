"""Windows installed-app discovery, fuzzy Malayalam/English matching, and window control."""

from __future__ import annotations

import difflib
import json
import os
import subprocess
from pathlib import Path
from typing import Any

from core.memory import OryonMemory, nfc


_APP_CACHE: list[dict[str, str]] | None = None

BUILTIN_LAUNCHERS: dict[str, str] = {
    "youtube": "https://www.youtube.com",
    "whatsapp": "whatsapp:",
    "chrome": "chrome.exe",
    "msedge": "msedge.exe",
    "edge": "msedge.exe",
    "notepad": "notepad.exe",
    "calc": "calc.exe",
    "calculator": "calc.exe",
    "explorer": "explorer.exe",
    "settings": "ms-settings:",
    "terminal": "wt.exe",
    "vscode": "code",
}


def discover_windows_apps(refresh: bool = False) -> list[dict[str, str]]:
    """Enumerate Start Menu shortcuts and UWP StartApps via PowerShell."""
    global _APP_CACHE
    if _APP_CACHE is not None and not refresh:
        return _APP_CACHE

    apps: list[dict[str, str]] = []
    seen: set[str] = set()

    try:
        ps = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-StartApps | ConvertTo-Json -Compress"],
            capture_output=True,
            text=True,
            timeout=8,
        )
        if ps.returncode == 0 and ps.stdout.strip():
            data = json.loads(ps.stdout)
            if isinstance(data, dict):
                data = [data]
            for row in data:
                name = str(row.get("Name", "")).strip()
                app_id = str(row.get("AppID", "")).strip()
                if name and app_id and name.lower() not in seen:
                    seen.add(name.lower())
                    apps.append({"name": name, "target": f"shell:AppsFolder\\{app_id}", "kind": "uwp"})
    except Exception:
        pass

    start_dirs = [
        Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        Path(os.environ.get("PROGRAMDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
    ]
    for root in start_dirs:
        if not root.exists():
            continue
        for lnk in root.rglob("*.lnk"):
            name = lnk.stem.strip()
            if name and name.lower() not in seen:
                seen.add(name.lower())
                apps.append({"name": name, "target": str(lnk), "kind": "lnk"})

    _APP_CACHE = apps
    return apps


def resolve_app_target(query: str, memory: OryonMemory) -> dict[str, Any]:
    """Resolve an English or Malayalam app query using aliases + fuzzy match."""
    q = nfc(query.strip().lower())
    for alias_row in memory.list_aliases("app"):
        if alias_row["alias"].lower() == q:
            q = alias_row["target"].lower()
            break

    if q in BUILTIN_LAUNCHERS:
        return {"name": q, "target": BUILTIN_LAUNCHERS[q], "kind": "builtin"}

    apps = discover_windows_apps()
    names = [a["name"] for a in apps]
    lower_map = {a["name"].lower(): a for a in apps}

    if q in lower_map:
        return lower_map[q]

    substr_hits = [a for a in apps if q in a["name"].lower()]
    if substr_hits:
        return min(substr_hits, key=lambda a: len(a["name"]))

    matches = difflib.get_close_matches(q, [n.lower() for n in names], n=1, cutoff=0.55)
    if matches:
        return lower_map[matches[0]]

    alias_names = [r["alias"] for r in memory.list_aliases("app")]
    alias_hits = difflib.get_close_matches(q, alias_names, n=1, cutoff=0.6)
    if alias_hits:
        for r in memory.list_aliases("app"):
            if r["alias"] == alias_hits[0]:
                t = r["target"].lower()
                if t in BUILTIN_LAUNCHERS:
                    return {"name": t, "target": BUILTIN_LAUNCHERS[t], "kind": "builtin"}
                if t in lower_map:
                    return lower_map[t]

    return {"name": query, "target": query, "kind": "raw"}


def launch_target(target: str) -> None:
    if target.startswith(("http://", "https://", "whatsapp:", "ms-settings:", "shell:")):
        os.startfile(target)
        return
    try:
        os.startfile(target)
    except OSError:
        subprocess.Popen(["cmd", "/c", "start", "", target], shell=False)


def _is_oryon_hud_title(title: str) -> bool:
    t = title.lower()
    return "oryon hud" in t or "oryon —" in t


def focus_window_by_title(title_query: str) -> dict[str, Any]:
    try:
        from pywinauto import Desktop

        windows = Desktop(backend="uia").windows()
        q = title_query.lower().strip()
        for w in windows:
            title = w.window_text() or ""
            if _is_oryon_hud_title(title):
                continue
            if q in title.lower():
                w.set_focus()
                return {"focused": title}
        return {"error": f"No matching non-HUD window found for '{title_query}'"}
    except Exception as exc:
        return {"error": str(exc)}


def close_app_by_name(app_name: str) -> dict[str, Any]:
    import psutil

    q = app_name.lower().strip()
    if "oryon" in q:
        return {"error": "Refusing to close ORYON itself."}
    closed: list[str] = []
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            pname = (proc.info["name"] or "").lower()
            if q in pname and "oryon" not in pname:
                proc.terminate()
                closed.append(f"{proc.info['name']}({proc.info['pid']})")
        except Exception:
            pass
    return {"closed": closed, "count": len(closed)}


def apply_window_layout(title_query: str, layout: str) -> dict[str, Any]:
    """Arrange a non-HUD window: left | right | maximize | minimize | restore."""
    try:
        import win32con
        import win32gui
        import ctypes

        user32 = ctypes.windll.user32
        sw = user32.GetSystemMetrics(0)
        sh = user32.GetSystemMetrics(1)
        q = title_query.lower().strip()
        matched: list[int] = []

        def enum_cb(hwnd: int, _: Any) -> None:
            if not win32gui.IsWindowVisible(hwnd):
                return
            title = win32gui.GetWindowText(hwnd) or ""
            if _is_oryon_hud_title(title):
                return
            if q in title.lower():
                matched.append(hwnd)

        win32gui.EnumWindows(enum_cb, None)
        if not matched:
            return {"error": f"Window '{title_query}' not found."}

        hwnd = matched[0]
        mode = layout.lower().strip()
        if mode == "maximize":
            win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE)
        elif mode == "minimize":
            win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
        elif mode == "restore":
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        elif mode == "left":
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.MoveWindow(hwnd, 0, 0, sw // 2, sh - 48, True)
        elif mode == "right":
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.MoveWindow(hwnd, sw // 2, 0, sw // 2, sh - 48, True)
        else:
            return {"error": f"Unsupported layout: {layout}"}
        return {"window": win32gui.GetWindowText(hwnd), "layout": mode}
    except Exception as exc:
        return {"error": str(exc)}
