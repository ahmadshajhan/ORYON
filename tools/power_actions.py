"""ORYON Real Windows Power Actions:
- In-tab YouTube control (Shift+N next, K play/pause, M mute, F fullscreen, J/L seek) — NO new tabs!
- Live Google Search & ChatGPT query launcher
- Real Wikimedia Commons HD image downloader + Win32 desktop wallpaper setter (zero CAPTCHA/bypass!)
- Real yt-dlp video downloader (URL or ytsearch1:query -> Downloads/ORYON_Downloads)
- Safe Windows system changes (Dark/Light mode, Settings pages, Lock, Minimize All)
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from core.config import ROOT_DIR
from core.platform import is_windows, open_uri_or_path
from tools.windows_apps import _bring_win32_foreground

WALLPAPER_DIR = ROOT_DIR / "data" / "wallpapers"
DOWNLOAD_DIR = Path.home() / "Downloads" / "ORYON_Downloads"
USER_AGENT = "ORYONAssistant/1.0 (https://github.com/ahmadshajhan/ORYON; desktop-automation)"


def _send_win32_combo(vks: list[int]) -> None:
    if not is_windows():
        return
    import ctypes
    user32 = ctypes.windll.user32
    for vk in vks:
        user32.keybd_event(vk, 0, 0, 0)
    time.sleep(0.04)
    for vk in reversed(vks):
        user32.keybd_event(vk, 0, 2, 0)


def youtube_in_tab_control(action: str = "next") -> dict[str, Any]:
    """Control the ALREADY OPEN YouTube browser tab directly via native shortcuts (NO new tab opened!)."""
    act = (action or "next").strip().lower()
    if os.environ.get("ORYON_AUTOMATION_DRY_RUN") == "1":
        return {"status": "dry_run", "action": act, "tab_mode": "current_tab"}

    focused = False
    for hint in ("youtube", "chrome", "edge", "firefox"):
        if _bring_win32_foreground(hint):
            focused = True
            break
    if not focused:
        return {
            "status": "no_window",
            "action": act,
            "message": "No open YouTube browser window found. Say 'open YouTube' first.",
        }

    time.sleep(0.18)
    vk_map = {
        "next": [0x10, 0x4E],          # Shift + N (YouTube next video)
        "prev": [0x10, 0x50],          # Shift + P (YouTube previous video)
        "previous": [0x10, 0x50],
        "pause": [0x4B],               # K
        "play": [0x4B],                # K
        "play_pause": [0x4B],          # K
        "mute": [0x4D],                # M
        "unmute": [0x4D],              # M
        "fullscreen": [0x46],          # F
        "forward": [0x4C],             # L (+10s)
        "rewind": [0x4A],              # J (-10s)
        "backward": [0x4A],
        "captions": [0x43],            # C
    }
    combo = vk_map.get(act)
    if combo is None:
        return {"status": "failed", "error": f"Unknown YouTube control action '{action}'"}
    _send_win32_combo(combo)
    return {"status": "done", "action": act, "tab_mode": "current_tab", "focused": True}


def google_search_open(query: str) -> dict[str, Any]:
    """Open live Google Search results in the default browser and focus it."""
    q = (query or "").strip()
    if not q:
        return {"status": "failed", "error": "Empty search query"}
    url = "https://www.google.com/search?" + urllib.parse.urlencode({"q": q})
    if os.environ.get("ORYON_AUTOMATION_DRY_RUN") == "1":
        return {"status": "dry_run", "query": q, "url": url}
    op = open_uri_or_path(url)
    _bring_win32_foreground("chrome") or _bring_win32_foreground("edge")
    return {"status": "done", "query": q, "url": url, **op}


def chatgpt_ask_open(query: str) -> dict[str, Any]:
    """Open ChatGPT pre-populated with the user's question in the default browser."""
    q = (query or "").strip()
    if not q:
        url = "https://chatgpt.com/"
    else:
        url = "https://chatgpt.com/?" + urllib.parse.urlencode({"q": q})
    if os.environ.get("ORYON_AUTOMATION_DRY_RUN") == "1":
        return {"status": "dry_run", "query": q, "url": url}
    op = open_uri_or_path(url)
    _bring_win32_foreground("chrome") or _bring_win32_foreground("edge")
    return {"status": "done", "query": q, "url": url, **op}


def _fetch_wikimedia_image(query: str, min_width: int = 800) -> tuple[bytes, str, str]:
    """Fetch a verified free HD JPEG/PNG image via Openverse public CC API (landscape-preferred)."""
    clean_q = (query or "mountain sunset landscape").strip()
    candidates: list[tuple[int, str, str]] = []

    # Primary: Openverse Creative Commons API (fast, reliable, zero API key!)
    try:
        ov_params = urllib.parse.urlencode({"q": clean_q, "page_size": "15", "aspect_ratio": "wide"})
        ov_url = f"https://api.openverse.org/v1/images/?{ov_params}"
        req = urllib.request.Request(ov_url, headers={"User-Agent": "Mozilla/5.0 " + USER_AGENT})
        with urllib.request.urlopen(req, timeout=12) as resp:
            ov = json.loads(resp.read().decode("utf-8", errors="replace"))
        for item in (ov.get("results") or []):
            dl = str(item.get("url") or "")
            if not dl.startswith("http"):
                continue
            w = int(item.get("width") or 0)
            h = int(item.get("height") or 0)
            if w and w < min_width:
                continue
            if h and h < 480:
                continue
            score = (10000 if w >= h else 0) + min(w or 1200, 2560)
            candidates.append((score, dl, str(item.get("title") or clean_q)))
    except Exception:
        pass

    # Fallback: Openverse without strict aspect_ratio
    if not candidates:
        try:
            ov_params = urllib.parse.urlencode({"q": clean_q, "page_size": "12"})
            req = urllib.request.Request(f"https://api.openverse.org/v1/images/?{ov_params}", headers={"User-Agent": "Mozilla/5.0 " + USER_AGENT})
            with urllib.request.urlopen(req, timeout=12) as resp:
                ov = json.loads(resp.read().decode("utf-8", errors="replace"))
            for item in (ov.get("results") or []):
                dl = str(item.get("url") or "")
                if dl.startswith("http"):
                    candidates.append((5000, dl, str(item.get("title") or clean_q)))
        except Exception:
            pass

    if not candidates:
        raise RuntimeError(f"No suitable HD image found for '{clean_q}'")
    candidates.sort(key=lambda x: x[0], reverse=True)

    from PIL import Image
    last_err: Exception | None = None
    for _, dl_url, title in candidates[:6]:
        try:
            img_req = urllib.request.Request(dl_url, headers={"User-Agent": "Mozilla/5.0 " + USER_AGENT})
            with urllib.request.urlopen(img_req, timeout=14) as r:
                raw = r.read()
            im = Image.open(io.BytesIO(raw))
            im.load()
            if im.width < 640 or im.height < 360:
                continue
            buf = io.BytesIO()
            im.convert("RGB").save(buf, format="JPEG", quality=92)
            return buf.getvalue(), title, dl_url
        except Exception as exc:
            last_err = exc
            continue
    raise RuntimeError(f"Could not download a valid HD image for '{clean_q}': {last_err}")


def set_windows_wallpaper(image_path: Path) -> bool:
    """Apply image_path as the live Windows desktop wallpaper via SystemParametersInfoW."""
    if not is_windows():
        return False
    import ctypes
    SPI_SETDESKWALLPAPER = 20
    SPIF_UPDATEINIFILE = 0x01
    SPIF_SENDCHANGE = 0x02
    ok = ctypes.windll.user32.SystemParametersInfoW(
        SPI_SETDESKWALLPAPER, 0, str(image_path.resolve()), SPIF_UPDATEINIFILE | SPIF_SENDCHANGE
    )
    return bool(ok)


def download_image(query: str, apply_wallpaper: bool = False) -> dict[str, Any]:
    """Download a verified HD image to Downloads/ORYON_Downloads (and optionally set as wallpaper)."""
    q = (query or "nature mountain wallpaper").strip()
    if os.environ.get("ORYON_AUTOMATION_DRY_RUN") == "1":
        return {"status": "dry_run", "query": q, "apply_wallpaper": apply_wallpaper}
    raw_jpg, title, src_url = _fetch_wikimedia_image(q)
    target_dir = WALLPAPER_DIR if apply_wallpaper else DOWNLOAD_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "_", q.lower()).strip("_")[:32] or "image"
    digest = hashlib.sha256(src_url.encode("utf-8")).hexdigest()[:8]
    out = target_dir / f"{slug}_{digest}.jpg"
    out.write_bytes(raw_jpg)

    wp_ok = False
    if apply_wallpaper:
        wp_ok = set_windows_wallpaper(out)
        # Also mirror a copy in Downloads so user can browse it easily
        DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
        (DOWNLOAD_DIR / out.name).write_bytes(raw_jpg)
    return {
        "status": "done",
        "query": q,
        "title": title,
        "source_url": src_url,
        "path": str(out),
        "bytes": len(raw_jpg),
        "wallpaper_applied": wp_ok,
    }


def download_video(url_or_query: str) -> dict[str, Any]:
    """Download a video via yt-dlp into Downloads/ORYON_Downloads (direct URL or search query)."""
    q = (url_or_query or "").strip()
    if not q:
        return {"status": "failed", "error": "Empty video URL or search query"}
    if os.environ.get("ORYON_AUTOMATION_DRY_RUN") == "1":
        return {"status": "dry_run", "query": q}

    import yt_dlp
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    target = q if q.startswith(("http://", "https://")) else f"ytsearch1:{q}"
    opts = {
        "outtmpl": str(DOWNLOAD_DIR / "%(title).70s.%(ext)s"),
        "format": "best[ext=mp4][height<=1080]/best[height<=1080]/best",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 20,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(target, download=True)
        entry = (info.get("entries") or [info])[0] if info else {}
        fn = ydl.prepare_filename(entry) if entry else ""
    return {
        "status": "done",
        "query": q,
        "title": str(entry.get("title", "")),
        "path": fn,
        "duration_s": entry.get("duration"),
        "folder": str(DOWNLOAD_DIR),
    }


def apply_system_setting(setting: str, value: str = "") -> dict[str, Any]:
    """Apply safe Windows system settings (dark/light mode, settings pages, lock, minimize all)."""
    st = (setting or "").strip().lower()
    if os.environ.get("ORYON_AUTOMATION_DRY_RUN") == "1":
        return {"status": "dry_run", "setting": st, "value": value}

    if st in ("dark_mode", "light_mode"):
        if not is_windows():
            return {"status": "unsupported", "setting": st}
        import winreg
        val = 0 if st == "dark_mode" else 1
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "AppsUseLightTheme", 0, winreg.REG_DWORD, val)
            winreg.SetValueEx(k, "SystemUsesLightTheme", 0, winreg.REG_DWORD, val)
        return {"status": "done", "setting": st, "theme": "dark" if val == 0 else "light"}

    if st == "minimize_all":
        _send_win32_combo([0x5B, 0x44])  # Win + D
        return {"status": "done", "setting": st}

    if st == "lock_screen" and is_windows():
        import ctypes
        ctypes.windll.user32.LockWorkStation()
        return {"status": "done", "setting": st}

    ms_pages = {
        "display": "ms-settings:display",
        "sound": "ms-settings:sound",
        "bluetooth": "ms-settings:bluetooth",
        "wifi": "ms-settings:network-wifi",
        "battery": "ms-settings:powersleep",
        "personalization": "ms-settings:personalization-background",
        "settings": "ms-settings:",
    }
    if st in ms_pages:
        op = open_uri_or_path(ms_pages[st])
        return {"status": "done", "setting": st, **op}

    return {"status": "failed", "error": f"Unknown system setting '{setting}'"}
