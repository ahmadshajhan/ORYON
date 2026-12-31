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
import logging
import os
import re

logger = logging.getLogger(__name__)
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
    except Exception as exc:
        logger.debug("Primary Wikimedia image search failed for %s: %s", clean_q, exc)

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
        except Exception as exc:
            logger.debug("Fallback image search failed for %s: %s", clean_q, exc)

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


# ----------------------- Phase 14 Power Actions -----------------------

import datetime
import subprocess
import threading

_REC_LOCK = threading.Lock()
_REC_PROC: subprocess.Popen[bytes] | None = None
_REC_PATH: Path | None = None
_REC_STARTED_AT: float = 0.0


def tell_current_time() -> dict[str, Any]:
    """Return accurate local date, weekday, and 12-hour clock time (EN + ML)."""
    now = datetime.datetime.now().astimezone()
    time_12 = now.strftime("%I:%M %p").lstrip("0")
    date_str = now.strftime("%A, %B %d, %Y")
    tz_name = now.tzname() or "IST"
    return {
        "status": "done",
        "iso": now.isoformat(timespec="seconds"),
        "time_12h": time_12,
        "date": date_str,
        "tz": tz_name,
        "reply_en": f"It is {time_12} ({tz_name}) on {date_str}.",
        "reply_ml": f"ഇപ്പോൾ സമയം {time_12} ആണ് ({date_str}).",
    }


def screen_record_control(action: str = "start", max_duration_s: int = 1800) -> dict[str, Any]:
    """Start, stop, or inspect a real FFmpeg gdigrab desktop MP4 recording in Downloads/ORYON_Downloads."""
    global _REC_PROC, _REC_PATH, _REC_STARTED_AT
    act = (action or "status").strip().lower()
    if os.environ.get("ORYON_AUTOMATION_DRY_RUN") == "1":
        return {"status": "dry_run", "action": act}

    with _REC_LOCK:
        running = _REC_PROC is not None and _REC_PROC.poll() is None

        if act == "status":
            return {
                "status": "recording" if running else "idle",
                "path": str(_REC_PATH) if _REC_PATH else "",
                "elapsed_s": round(time.time() - _REC_STARTED_AT, 1) if running else 0.0,
            }

        if act == "start":
            if running and _REC_PATH is not None:
                return {
                    "status": "already_recording",
                    "path": str(_REC_PATH),
                    "elapsed_s": round(time.time() - _REC_STARTED_AT, 1),
                }
            if not is_windows():
                return {"status": "unsupported", "error": "gdigrab recording is Windows-only"}
            DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            out_path = DOWNLOAD_DIR / f"ORYON_Rec_{ts}.mp4"
            dur = max(3, min(int(max_duration_s or 1800), 3600))
            cmd = [
                "ffmpeg", "-y",
                "-f", "gdigrab",
                "-framerate", "30",
                "-draw_mouse", "1",
                "-t", str(dur),
                "-i", "desktop",
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                str(out_path),
            ]
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            _REC_PROC = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=flags,
            )
            _REC_PATH = out_path
            _REC_STARTED_AT = time.time()
            time.sleep(0.35)
            if _REC_PROC.poll() is not None:
                rc = _REC_PROC.returncode
                _REC_PROC = None
                return {"status": "failed", "error": f"FFmpeg exited immediately (rc={rc})"}
            return {
                "status": "recording",
                "action": "start",
                "pid": _REC_PROC.pid,
                "path": str(out_path),
                "max_duration_s": dur,
            }

        if act == "stop":
            if not running or _REC_PROC is None:
                return {"status": "idle", "message": "No active screen recording."}
            proc = _REC_PROC
            out_p = _REC_PATH
            elapsed = round(time.time() - _REC_STARTED_AT, 1)
            try:
                if proc.stdin:
                    proc.stdin.write(b"q\n")
                    proc.stdin.flush()
                proc.wait(timeout=8.0)
            except Exception:
                try:
                    proc.terminate()
                    proc.wait(timeout=4.0)
                except Exception:
                    proc.kill()
            _REC_PROC = None
            size_b = out_p.stat().st_size if out_p and out_p.exists() else 0
            return {
                "status": "stopped",
                "action": "stop",
                "path": str(out_p) if out_p else "",
                "bytes": size_b,
                "elapsed_s": elapsed,
            }

        return {"status": "failed", "error": f"Unknown screen record action '{action}'"}


def youtube_shorts_scroll(direction: str = "next", count: int = 1) -> dict[str, Any]:
    """Scroll YouTube Shorts up/down in the currently open YouTube browser tab (NO new tab!)."""
    d = (direction or "next").strip().lower()
    steps = max(1, min(int(count or 1), 10))
    if os.environ.get("ORYON_AUTOMATION_DRY_RUN") == "1":
        return {"status": "dry_run", "direction": d, "count": steps, "tab_mode": "current_tab"}

    focused = False
    for hint in ("youtube", "chrome", "edge", "firefox"):
        if _bring_win32_foreground(hint):
            focused = True
            break
    if not focused:
        return {"status": "no_window", "message": "No open YouTube tab found. Say 'open YouTube' first."}
    vk = 0x26 if d in ("prev", "previous", "up", "back") else 0x28  # VK_UP / VK_DOWN
    time.sleep(0.15)
    for _ in range(steps):
        _send_win32_combo([vk])
        time.sleep(0.18)
    return {"status": "done", "direction": "prev" if vk == 0x26 else "next", "count": steps, "focused": True}


def youtube_select_nth_or_title(index: int = 1, title_query: str = "") -> dict[str, Any]:
    """Select the 1st/2nd/Nth or title-matched video visible on the currently open YouTube page."""
    from tools.screen_browser import select_video_on_screen
    if os.environ.get("ORYON_AUTOMATION_DRY_RUN") == "1":
        return {"status": "dry_run", "index": max(1, int(index)), "title_query": title_query}
    res = select_video_on_screen(index=max(1, int(index)), title_query=title_query, dry_run=False)
    return {"status": "done" if res.get("ok") else "failed", **res}


def person_deep_search(name: str, open_results: bool = False) -> dict[str, Any]:
    """Look up a person/entity via Wikipedia REST summary + DuckDuckGo snippets + YouTube channel link."""
    q = (name or "").strip()
    if not q:
        return {"status": "failed", "error": "Empty person name"}

    yt_url = "https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": f"{q} official channel"})
    web_url = "https://www.google.com/search?" + urllib.parse.urlencode({"q": f"{q} biography career latest"})
    wiki_summary = ""
    wiki_title = ""
    wiki_url = ""
    ddg_results: list[dict[str, str]] = []

    if os.environ.get("ORYON_AUTOMATION_DRY_RUN") == "1":
        return {
            "status": "dry_run",
            "name": q,
            "youtube_channel_search": yt_url,
            "web_search_url": web_url,
        }

    # 1) Wikipedia REST Summary (clean, zero key, structured!)
    try:
        slug = urllib.parse.quote(q.replace(" ", "_"))
        wreq = urllib.request.Request(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}",
            headers={"User-Agent": USER_AGENT},
        )
        with urllib.request.urlopen(wreq, timeout=8) as r:
            wd = json.loads(r.read().decode("utf-8", errors="replace"))
        if wd.get("type") != "disambiguation":
            wiki_title = str(wd.get("title") or "")
            wiki_summary = str(wd.get("extract") or "")[:650]
            wiki_url = str((wd.get("content_urls") or {}).get("desktop", {}).get("page") or "")
    except Exception as exc:
        logger.debug("Wikipedia summary lookup failed: %s", exc)

    # 2) DuckDuckGo HTML snippets (bio / latest locations / news / YouTube links)
    try:
        from tools.web_media import search_web_ddg
        ddg = search_web_ddg(f"{q} who is biography youtube latest", max_results=5)
        ddg_results = list(ddg.get("untrusted_results") or [])
    except Exception as exc:
        logger.debug("DDG lookup failed for %s: %s", q, exc)

    if open_results:
        open_uri_or_path(wiki_url or web_url)
        open_uri_or_path(yt_url)

    short_sum = wiki_summary or (ddg_results[0]["snippet"] if ddg_results else f"Searched web & YouTube for {q}.")
    return {
        "status": "done",
        "name": q,
        "wiki_title": wiki_title,
        "wiki_url": wiki_url,
        "summary": short_sum,
        "youtube_channel_search": yt_url,
        "web_search_url": web_url,
        "untrusted_results": ddg_results,
    }


def game_play_control(game_name: str = "", keys: list[str] | None = None, hold_ms: int = 240) -> dict[str, Any]:
    """Focus or launch an installed Windows game and send bounded safe keyboard play actions.

    Never bypasses anti-cheat, DRM, or protected system windows.
    """
    gn = (game_name or "").strip()
    seq = [k.lower().strip() for k in (keys or ["w", "space", "d", "w"])][:10]
    hold_s = max(0.05, min(float(hold_ms or 240) / 1000.0, 0.8))

    if os.environ.get("ORYON_AUTOMATION_DRY_RUN") == "1":
        return {"status": "dry_run", "game": gn or "active_game", "keys": seq, "hold_ms": int(hold_s * 1000)}

    vk_table = {
        "w": 0x57, "a": 0x41, "s": 0x53, "d": 0x44,
        "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
        "space": 0x20, "enter": 0x0D, "e": 0x45, "shift": 0x10,
    }
    valid_vks = [vk_table[k] for k in seq if k in vk_table]
    if not valid_vks:
        return {"status": "failed", "error": "No safe play keys specified."}

    focused = False
    hints = [gn] if gn else []
    hints += ["oryon", "solitaire", "minesweeper", "xbox", "steam", "game"]
    for h in hints:
        if h and _bring_win32_foreground(h):
            focused = True
            gn = gn or h
            break

    if not focused and gn:
        # Try launching common safe built-in Windows/user game shortcuts
        builtin = {
            "solitaire": "ms-solitaire:",
            "oryon": r"C:\OryonUnity\Builds\ORYON_World\ORYON.exe",
            "xbox": "xbox:",
        }
        tgt = builtin.get(gn.lower())
        if tgt:
            open_uri_or_path(tgt)
            time.sleep(0.8)
            focused = _bring_win32_foreground(gn)

    if not focused:
        return {"status": "no_window", "game": gn, "message": "Open the game window first, then ask ORYON to play."}

    if not is_windows():
        return {"status": "unsupported"}

    import ctypes
    user32 = ctypes.windll.user32
    played: list[str] = []
    for k in seq:
        vk = vk_table.get(k)
        if vk is None:
            continue
        user32.keybd_event(vk, 0, 0, 0)
        time.sleep(hold_s)
        user32.keybd_event(vk, 0, 2, 0)
        time.sleep(0.08)
        played.append(k)
    return {"status": "done", "game": gn, "played_keys": played, "focused": True}
