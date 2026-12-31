"""Cross-platform installed-app discovery (.desktop / Flatpak / Snap on Linux; Start Menu / UWP on Windows) and window control."""

from __future__ import annotations

import configparser
import difflib
import json
import logging
import os
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any

from core.memory import OryonMemory, nfc

logger = logging.getLogger(__name__)
from core.platform import get_platform_info, is_linux, is_windows, open_uri_or_path


_APP_CACHE: list[dict[str, str]] | None = None

BUILTIN_LAUNCHERS_WIN: dict[str, str] = {
    "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com",
    "mail": "https://mail.google.com",
    "whatsapp": "whatsapp:",
    "steam": "steam:",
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

BUILTIN_LAUNCHERS_LINUX: dict[str, str] = {
    "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com",
    "mail": "https://mail.google.com",
    "whatsapp": "https://web.whatsapp.com",
    "chrome": "google-chrome",
    "chromium": "chromium",
    "firefox": "firefox",
    "edge": "microsoft-edge",
    "notepad": "gnome-text-editor",
    "calc": "gnome-calculator",
    "calculator": "gnome-calculator",
    "files": "nautilus",
    "explorer": "nautilus",
    "settings": "gnome-control-center",
    "terminal": "gnome-terminal",
    "vscode": "code",
}


def parse_desktop_file(path: Path) -> dict[str, str] | None:
    """Parse a Freedesktop .desktop file cleanly without failing on localized keys."""
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        cp.read(path, encoding="utf-8")
    except Exception:
        return None
    if not cp.has_section("Desktop Entry"):
        return None
    entry = cp["Desktop Entry"]
    if entry.get("NoDisplay", "false").strip().lower() == "true":
        return None
    if entry.get("Hidden", "false").strip().lower() == "true":
        return None
    if entry.get("Type", "Application").strip() != "Application":
        return None
    name = entry.get("Name", "").strip()
    exec_line = entry.get("Exec", "").strip()
    if not name or not exec_line:
        return None
    # Strip field codes (%u, %f, %U, %F, %i, %c, %k)
    cleaned_exec = " ".join(tok for tok in shlex.split(exec_line) if not tok.startswith("%"))
    return {
        "name": name,
        "target": str(path),
        "desktop_id": path.name,
        "exec": cleaned_exec,
        "kind": "desktop",
    }


def _discover_linux_apps() -> list[dict[str, str]]:
    apps: list[dict[str, str]] = []
    seen: set[str] = set()
    app_dirs = [
        Path.home() / ".local" / "share" / "applications",
        Path("/usr/local/share/applications"),
        Path("/usr/share/applications"),
        Path.home() / ".local" / "share" / "flatpak" / "exports" / "share" / "applications",
        Path("/var/lib/flatpak/exports/share/applications"),
        Path("/var/lib/snapd/desktop/applications"),
    ]
    for d in app_dirs:
        if not d.exists():
            continue
        for df in d.rglob("*.desktop"):
            parsed = parse_desktop_file(df)
            if not parsed:
                continue
            key = parsed["name"].lower()
            if key not in seen:
                seen.add(key)
                apps.append(parsed)
    return apps


def _discover_win_apps() -> list[dict[str, str]]:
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
    except Exception as exc:
        logger.debug("UWP app discovery skipped: %s", exc)

    start_dirs = [
        Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        Path(os.environ.get("PROGRAMDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        Path.home() / "Desktop",
        Path(os.environ.get("PUBLIC", "C:\\Users\\Public")) / "Desktop",
    ]
    for root in start_dirs:
        if not root.exists():
            continue
        for lnk in list(root.rglob("*.lnk")) + list(root.rglob("*.url")):
            name = lnk.stem.strip()
            if name and name.lower() not in seen:
                seen.add(name.lower())
                apps.append({"name": name, "target": str(lnk), "kind": lnk.suffix.lstrip(".")})

    # Discover installed Steam games cleanly
    steam_dirs = [
        Path(os.environ.get("PROGRAMFILES(X86)", "C:\\Program Files (x86)")) / "Steam" / "steamapps",
        Path("D:\\SteamLibrary\\steamapps"),
    ]
    for sdir in steam_dirs:
        if not sdir.exists():
            continue
        for acf in sdir.glob("appmanifest_*.acf"):
            try:
                txt = acf.read_text(encoding="utf-8", errors="ignore")
                import re

                m_id = re.search(r'"appid"\s+"(\d+)"', txt)
                m_nm = re.search(r'"name"\s+"([^"]+)"', txt)
                if m_id and m_nm:
                    gname = m_nm.group(1).strip()
                    if gname and gname.lower() not in seen:
                        seen.add(gname.lower())
                        apps.append({"name": gname, "target": f"steam://rungameid/{m_id.group(1)}", "kind": "steam_game"})
            except Exception as exc:
                logger.debug("Steam manifest scan skipped: %s", exc)
    return apps


def discover_desktop_apps(refresh: bool = False) -> list[dict[str, str]]:
    """Enumerate installed apps cross-platform (Start Menu/UWP on Windows; .desktop/Flatpak/Snap on Linux)."""
    global _APP_CACHE
    if _APP_CACHE is not None and not refresh:
        return _APP_CACHE
    _APP_CACHE = _discover_win_apps() if is_windows() else _discover_linux_apps()
    return _APP_CACHE


# Backward-compatible alias for Phase 1 callers
discover_windows_apps = discover_desktop_apps


def resolve_app_target(query: str, memory: OryonMemory) -> dict[str, Any]:
    """Resolve an English or Malayalam app query using aliases + fuzzy match."""
    q = nfc(query.strip().lower())
    for alias_row in memory.list_aliases("app"):
        if alias_row["alias"].lower() == q:
            q = alias_row["target"].lower()
            break

    builtins = BUILTIN_LAUNCHERS_WIN if is_windows() else BUILTIN_LAUNCHERS_LINUX
    if q in builtins:
        return {"name": q, "target": builtins[q], "kind": "builtin"}

    apps = discover_desktop_apps()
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
                if t in builtins:
                    return {"name": t, "target": builtins[t], "kind": "builtin"}
                if t in lower_map:
                    return lower_map[t]

    return {"name": query, "target": query, "kind": "raw"}


def _bring_win32_foreground(title_hint: str) -> bool:
    """Best-effort Win32 SetForegroundWindow bypassing HUD so launched apps appear visibly on top."""
    if not is_windows() or not title_hint:
        return False
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        matched_hwnd = None
        hint = title_hint.lower().strip()

        EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

        def _cb(hwnd: int, _lp: int) -> bool:
            nonlocal matched_hwnd
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value
            if _is_oryon_hud_title(title):
                return True
            if hint in title.lower():
                matched_hwnd = hwnd
                return False
            return True

        user32.EnumWindows(EnumWindowsProc(_cb), 0)
        if matched_hwnd:
            fg = user32.GetForegroundWindow()
            cur_tid = kernel32.GetCurrentThreadId()
            fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
            if fg_tid and fg_tid != cur_tid:
                user32.AttachThreadInput(fg_tid, cur_tid, True)
            user32.ShowWindow(matched_hwnd, 9)  # SW_RESTORE
            user32.BringWindowToTop(matched_hwnd)
            user32.SetForegroundWindow(matched_hwnd)
            if fg_tid and fg_tid != cur_tid:
                user32.AttachThreadInput(fg_tid, cur_tid, False)
            return True
    except Exception as exc:
        logger.debug("Window focus helper failed: %s", exc)
    return False


def launch_target(target: str, focus_hint: str = "") -> dict[str, Any]:
    """Launch a resolved app, desktop entry, binary, or URI cross-platform and bring window forward."""
    if is_windows():
        import threading
        import time

        res = open_uri_or_path(target)
        if res.get("status") != "done":
            try:
                subprocess.Popen(["cmd", "/c", "start", "", target], shell=False)
                res = {"status": "unverified", "target": target, "backend": "cmd_start"}
            except Exception as exc:
                return {"status": "failed", "target": target, "error": str(exc)}

        hint = focus_hint
        if not hint:
            tl = target.lower()
            if "youtube" in tl:
                hint = "youtube"
            elif "mail.google" in tl:
                hint = "gmail"
            elif "whatsapp" in tl:
                hint = "whatsapp"
            elif target.endswith((".lnk", ".url")):
                hint = Path(target).stem

        if hint:
            def _delayed_focus() -> None:
                for delay in (0.45, 0.9, 1.6):
                    time.sleep(delay)
                    if _bring_win32_foreground(hint):
                        return
                    if hint in ("youtube", "gmail") and (_bring_win32_foreground("chrome") or _bring_win32_foreground("edge")):
                        return

            threading.Thread(target=_delayed_focus, daemon=True).start()
        return res

    # Linux path
    if target.startswith(("http://", "https://", "mailto:", "file://")):
        return open_uri_or_path(target)

    if target.endswith(".desktop") and Path(target).exists():
        if shutil.which("gio"):
            proc = subprocess.Popen(["gio", "launch", target], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, start_new_session=True)
            try:
                rc = proc.wait(timeout=0.7)
                return {"status": "done" if rc == 0 else "failed", "target": target, "backend": "gio_launch"}
            except subprocess.TimeoutExpired:
                return {"status": "unverified", "target": target, "backend": "gio_launch"}
        if shutil.which("gtk-launch"):
            proc = subprocess.Popen(["gtk-launch", Path(target).name], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, start_new_session=True)
            try:
                rc = proc.wait(timeout=0.7)
                return {"status": "done" if rc == 0 else "failed", "target": target, "backend": "gtk-launch"}
            except subprocess.TimeoutExpired:
                return {"status": "unverified", "target": target, "backend": "gtk-launch"}

    exe = shutil.which(target)
    if exe:
        try:
            proc = subprocess.Popen([exe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return {"status": "done" if proc.poll() is None else "failed", "target": target, "pid": proc.pid, "backend": "exec"}
        except Exception as exc:
            return {"status": "failed", "target": target, "error": str(exc)}

    if shutil.which("gtk-launch") and not os.path.sep in target:
        try:
            proc = subprocess.Popen(["gtk-launch", target], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, start_new_session=True)
            rc = proc.wait(timeout=0.8)
            if rc == 0:
                return {"status": "done", "target": target, "backend": "gtk-launch"}
        except subprocess.TimeoutExpired:
            return {"status": "unverified", "target": target, "backend": "gtk-launch"}
        except Exception as exc:
            logger.debug("gtk-launch failed for %s: %s", target, exc)

    return open_uri_or_path(target)


def _is_oryon_hud_title(title: str) -> bool:
    t = title.lower()
    return "oryon hud" in t or "oryon —" in t or "oryon core" in t


def focus_window_by_title(title_query: str) -> dict[str, Any]:
    """Focus a non-HUD window on Windows or Linux X11; report honest status on Wayland."""
    if is_windows():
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
                    return {"status": "done", "focused": title}
            return {"status": "failed", "error": f"No matching non-HUD window found for '{title_query}'"}
        except Exception as exc:
            return {"status": "failed", "error": str(exc)}

    info = get_platform_info()
    sess = info.get("session_type", "unknown")
    if sess == "x11":
        if shutil.which("wmctrl"):
            r = subprocess.run(["wmctrl", "-a", title_query], capture_output=True, text=True, timeout=4)
            if r.returncode == 0:
                if shutil.which("xdotool"):
                    chk = subprocess.run(["xdotool", "getactivewindow", "getwindowname"], capture_output=True, text=True, timeout=2)
                    active = chk.stdout.strip()
                    status = "done" if title_query.lower() in active.lower() else "unverified"
                    return {"status": status, "focused": active or title_query, "backend": "wmctrl"}
                return {"status": "unverified", "focused": title_query, "backend": "wmctrl"}
        if shutil.which("xdotool"):
            r = subprocess.run(
                ["xdotool", "search", "--name", title_query, "windowactivate"],
                capture_output=True,
                text=True,
                timeout=4,
            )
            if r.returncode == 0:
                return {"status": "done", "focused": title_query, "backend": "xdotool"}
        return {"status": "failed", "session": "x11", "error": f"Window '{title_query}' not found or wmctrl/xdotool not installed."}

    # Wayland compositor restriction (e.g., Ubuntu GNOME Wayland)
    return {
        "status": "unverified",
        "session": sess,
        "desktop": info.get("desktop"),
        "error": (
            f"{info.get('desktop', 'Wayland')} ({sess}) restricts cross-window focus from external apps. "
            "Use GNOME Overview (Super key), grant compositor Window Calls/RemoteDesktop permission, "
            "or switch to an X11 session at login for full window automation."
        ),
    }


def close_app_by_name(app_name: str) -> dict[str, Any]:
    import psutil

    q = app_name.lower().strip()
    if "oryon" in q:
        return {"status": "failed", "error": "Refusing to close ORYON itself."}
    closed: list[str] = []
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            pname = (proc.info["name"] or "").lower()
            if q in pname and "oryon" not in pname:
                proc.terminate()
                closed.append(f"{proc.info['name']}({proc.info['pid']})")
        except Exception as exc:
            logger.debug("Process terminate skipped: %s", exc)
    return {"status": "done" if closed else "failed", "closed": closed, "count": len(closed)}


def apply_window_layout(title_query: str, layout: str) -> dict[str, Any]:
    """Arrange a non-HUD window: left | right | maximize | minimize | restore."""
    if is_windows():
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
                return {"status": "failed", "error": f"Window '{title_query}' not found."}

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
                return {"status": "failed", "error": f"Unsupported layout: {layout}"}
            return {"status": "done", "window": win32gui.GetWindowText(hwnd), "layout": mode}
        except Exception as exc:
            return {"status": "failed", "error": str(exc)}

    info = get_platform_info()
    sess = info.get("session_type", "unknown")
    mode = layout.lower().strip()
    if sess == "x11" and shutil.which("wmctrl"):
        if mode == "maximize":
            r = subprocess.run(["wmctrl", "-r", title_query, "-b", "add,maximized_vert,maximized_horz"], capture_output=True, text=True, timeout=4)
        elif mode == "restore":
            r = subprocess.run(["wmctrl", "-r", title_query, "-b", "remove,maximized_vert,maximized_horz"], capture_output=True, text=True, timeout=4)
        elif mode in ("left", "right") and shutil.which("xdotool"):
            geom = subprocess.run(["xdotool", "getdisplaygeometry"], capture_output=True, text=True, timeout=2)
            parts = geom.stdout.strip().split()
            sw, sh = (int(parts[0]), int(parts[1])) if len(parts) == 2 else (1920, 1080)
            x = 0 if mode == "left" else sw // 2
            subprocess.run(["wmctrl", "-r", title_query, "-b", "remove,maximized_vert,maximized_horz"], capture_output=True, timeout=2)
            r = subprocess.run(["wmctrl", "-r", title_query, "-e", f"0,{x},0,{sw // 2},{sh - 48}"], capture_output=True, text=True, timeout=4)
        elif mode == "minimize" and shutil.which("xdotool"):
            r = subprocess.run(["xdotool", "search", "--name", title_query, "windowminimize"], capture_output=True, text=True, timeout=4)
        else:
            return {"status": "failed", "session": "x11", "error": f"Unsupported layout '{layout}' or missing xdotool."}
        return {"status": "done" if r.returncode == 0 else "failed", "window": title_query, "layout": mode, "backend": "wmctrl"}

    return {
        "status": "unverified",
        "session": sess,
        "desktop": info.get("desktop"),
        "error": (
            f"Wayland session ({info.get('desktop')}) does not allow arbitrary external window tiling without compositor permission. "
            "Switch to X11 session at login if full window tiling via voice is required."
        ),
    }
