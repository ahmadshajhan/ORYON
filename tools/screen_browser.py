"""Unified Screen & Browser Automation (Option A: Playwright CDP DOM + Option B: PIL/Vision/UIA).

Supports:
- Option A (most accurate): Connect to the user's signed-in Microsoft Edge/Chrome via CDP
  (http://127.0.0.1:9222) to list/click the exact 1st/2nd/Nth or title-matched YouTube video
  and read open Webmail tabs (Gmail / Outlook / Yahoo) without storing any passwords.
- Option B (works on ANY window, zero browser restart): On-demand PIL screenshot + local
  Ollama vision (`gemma4:e2b`) + C++ `oryon_automate.dll` UI Automation link lookup & click.

Privacy & Safety:
- Screen capture is strictly ON-DEMAND (never continuous background recording).
- Webmail/page content is returned as untrusted data only (never executed).
- Respects `ORYON_AUTOMATION_DRY_RUN=1` and atomic C++ abort (`Ctrl+Shift+X`).
"""

from __future__ import annotations

import base64
import io
import json
import re
import time
import urllib.request
from pathlib import Path
from typing import Any

from core.config import ROOT_DIR, load_config
from core.privacy import sanitize_ui_text
from tools.automation_cpp import get_automation_bridge, log_automation_action

DEFAULT_CDP_URL = "http://127.0.0.1:9222"
SCREENSHOT_DIR = ROOT_DIR / "data" / "screenshots"

_YT_SKIP_WORDS = {
    "home", "shorts", "subscriptions", "you", "history", "playlists", "watch later",
    "liked videos", "search", "sign in", "create", "notifications", "guide", "settings",
    "report", "help", "send feedback", "share", "save", "subscribe", "like", "dislike",
    "sponsored", "ad", "skip", "play", "pause", "mute", "subtitles", "full screen", "youtube",
    "all", "music", "gaming", "live", "news", "podcasts", "mixes", "recently uploaded", "watched",
    "new to you", "filters", "explore", "trending", "shopping", "movies", "courses",
}


def cdp_is_available(cdp_url: str = DEFAULT_CDP_URL, timeout_s: float = 0.35) -> bool:
    """Fast local probe checking if Edge/Chrome remote debugging port is open."""
    try:
        with urllib.request.urlopen(f"{cdp_url.rstrip('/')}/json/version", timeout=timeout_s) as resp:
            return resp.status == 200
    except Exception:
        return False


def has_open_youtube_window() -> bool:
    """Fast Win32 check for an already-open visible browser window titled with YouTube."""
    import sys
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        found = False
        EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

        def _cb(hwnd: int, _lp: int) -> bool:
            nonlocal found
            if not user32.IsWindowVisible(hwnd):
                return True
            ln = user32.GetWindowTextLengthW(hwnd)
            if ln <= 0:
                return True
            buf = ctypes.create_unicode_buffer(ln + 1)
            user32.GetWindowTextW(hwnd, buf, ln + 1)
            t = buf.value.lower()
            if "oryon" in t:
                return True
            if "youtube" in t:
                found = True
                return False
            return True

        user32.EnumWindows(EnumProc(_cb), 0)
        return found
    except Exception:
        return False


def _parse_duration_secs(text: str) -> int | None:
    m = re.search(r"\b(\d+(?::\d{2}){1,2})\b", text or "")
    if not m:
        return None
    parts = [int(p) for p in m.group(1).split(":")]
    return sum(v * (60 ** idx) for idx, v in enumerate(reversed(parts)))


def _pick_video_candidate(
    videos: list[dict[str, Any]],
    index: int = 1,
    title_query: str = "",
) -> dict[str, Any] | None:
    """Select Nth (1-based) video or best title match from a list of visible video dicts."""
    if not videos:
        return None
    q = (title_query or "").strip().lower()
    if q:
        q_toks = [t for t in re.split(r"[^a-z0-9\u0d00-\u0d7f]+", q) if len(t) >= 2]
        if q_toks:
            scored: list[tuple[int, int, dict[str, Any]]] = []
            for v in videos:
                title = str(v.get("title", "")).lower()
                hits = sum(1 for t in q_toks if t in title)
                if hits > 0:
                    scored.append((hits, -int(v.get("index", 99)), v))
            if scored:
                scored.sort(reverse=True)
                return scored[0][2]
    idx_1 = max(1, int(index))
    for v in videos:
        if int(v.get("index", 0)) == idx_1:
            return v
    if idx_1 <= len(videos):
        return videos[idx_1 - 1]
    return None


def _filter_uia_video_elements(elements: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Filter raw UI Automation elements down to likely clickable YouTube video title links."""
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for el in elements or []:
        name = re.sub(r"\s+", " ", str(el.get("name", ""))).strip()
        ctype = int(el.get("control_type_id", 0))
        rect = el.get("rect") or [0, 0, 0, 0]
        if len(rect) != 4:
            continue
        x1, y1, x2, y2 = rect
        w, h = x2 - x1, y2 - y1
        # Keep Hyperlink (50005), Text (50020), Button (50000), ListItem (50007) with real screen box
        if ctype not in (50005, 50007, 50000, 50020):
            continue
        if w < 100 or h < 18 or y1 < 95:
            continue
        low = name.lower()
        if len(name) < 12 or low in _YT_SKIP_WORDS or "#shorts" in low or "sponsored" in low or "ad ·" in low:
            continue
        if re.match(r"^\d+:\d{2}(:\d{2})?$", name):
            continue
        if low in seen:
            continue
        seen.add(low)
        out.append({"index": len(out) + 1, "title": name[:140], "rect": rect, "source": "uia"})
    return out


# ----------------------- Option A: Playwright CDP DOM -----------------------

def list_youtube_videos_dom(cdp_url: str = DEFAULT_CDP_URL, max_items: int = 12) -> dict[str, Any]:
    """Read visible YouTube video cards (skipping Shorts & ads) from an open CDP browser tab."""
    if not cdp_is_available(cdp_url):
        return {"ok": False, "reason": "cdp_offline", "videos": []}
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(cdp_url, timeout=3000)
            page = None
            for ctx in browser.contexts:
                for pg in ctx.pages:
                    if "youtube.com" in (pg.url or "").lower():
                        page = pg
                        break
                if page:
                    break
            if page is None:
                return {"ok": False, "reason": "no_youtube_tab", "videos": []}

            raw = page.evaluate(
                """(maxItems) => {
                    const out = [];
                    const seen = new Set();
                    const cards = document.querySelectorAll('ytd-video-renderer, ytd-rich-item-renderer, ytd-compact-video-renderer');
                    for (const card of cards) {
                        const rect = card.getBoundingClientRect();
                        if (rect.width < 100 || rect.height < 60) continue;
                        const textLow = (card.innerText || '').toLowerCase();
                        if (textLow.includes('sponsored') || card.querySelector('ytd-ad-slot-renderer, ad-badge-view-model')) continue;
                        const a = card.querySelector('a#video-title-link, a#video-title, a.yt-lockup-metadata-view-model__title');
                        if (!a) continue;
                        const href = a.href || '';
                        if (!href.includes('/watch?v=') || href.includes('/shorts/')) continue;
                        const title = (a.getAttribute('title') || a.innerText || '').trim();
                        if (!title || seen.has(href)) continue;
                        seen.add(href);
                        const durEl = card.querySelector('span.ytd-thumbnail-overlay-time-status-renderer, badge-shape .badge-shape-wiz__text');
                        const dur = durEl ? (durEl.innerText || '').trim() : '';
                        out.push({ title, href, dur, top: Math.round(rect.top), left: Math.round(rect.left) });
                        if (out.length >= maxItems * 2) break;
                    }
                    return out;
                }""",
                max_items,
            )
            videos: list[dict[str, Any]] = []
            for row in raw or []:
                secs = _parse_duration_secs(str(row.get("dur", "")))
                if secs is not None and secs < 60:
                    continue
                videos.append({
                    "index": len(videos) + 1,
                    "title": str(row.get("title", "")).strip(),
                    "href": str(row.get("href", "")).strip(),
                    "duration": str(row.get("dur", "")).strip(),
                    "source": "cdp_dom",
                })
                if len(videos) >= max_items:
                    break
            return {"ok": len(videos) > 0, "tab_url": page.url, "videos": videos}
    except Exception as exc:
        return {"ok": False, "reason": f"{type(exc).__name__}: {exc}", "videos": []}


def click_youtube_video_dom(
    index: int = 1,
    title_query: str = "",
    cdp_url: str = DEFAULT_CDP_URL,
    dry_run: bool | None = None,
) -> dict[str, Any]:
    """Select & click the exact Nth or title-matched YouTube video inside an open CDP tab."""
    bridge = get_automation_bridge()
    dr = bridge.is_dry_run(dry_run)
    if dr:
        log_automation_action("yt_dom_click", {"index": index, "query": title_query}, "dry_run", dry_run=True)
        return {"ok": True, "dry_run": True, "method": "cdp_dom", "index": index, "query": title_query}

    listing = list_youtube_videos_dom(cdp_url=cdp_url)
    if not listing.get("ok"):
        return {"ok": False, "method": "cdp_dom", "error": listing.get("reason", "no_videos")}
    chosen = _pick_video_candidate(listing["videos"], index=index, title_query=title_query)
    if not chosen:
        return {"ok": False, "method": "cdp_dom", "error": f"Could not find video #{index} on the YouTube page."}
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(cdp_url, timeout=3000)
            for ctx in browser.contexts:
                for pg in ctx.pages:
                    if "youtube.com" in (pg.url or "").lower():
                        pg.goto(chosen["href"], wait_until="domcontentloaded", timeout=10000)
                        pg.bring_to_front()
                        log_automation_action("yt_dom_click", {"index": chosen["index"], "title": chosen["title"]}, "ok")
                        return {"ok": True, "method": "cdp_dom", "selected": chosen}
        return {"ok": False, "method": "cdp_dom", "error": "YouTube tab closed before click."}
    except Exception as exc:
        return {"ok": False, "method": "cdp_dom", "error": f"{type(exc).__name__}: {exc}"}


def read_webmail_dom(
    provider: str = "auto",
    max_items: int = 8,
    cdp_url: str = DEFAULT_CDP_URL,
    dry_run: bool | None = None,
) -> dict[str, Any]:
    """Read visible email subjects/senders from an already-signed-in Webmail tab (Gmail/Outlook/Yahoo)."""
    bridge = get_automation_bridge()
    dr = bridge.is_dry_run(dry_run)
    if dr:
        log_automation_action("webmail_read_dom", {"provider": provider}, "dry_run", dry_run=True)
        return {"ok": True, "dry_run": True, "method": "cdp_dom", "messages": []}
    if not cdp_is_available(cdp_url):
        return {"ok": False, "reason": "cdp_offline", "messages": []}

    hosts = {
        "gmail": ("mail.google.com",),
        "outlook": ("outlook.live.com", "outlook.office.com", "outlook.office365.com"),
        "yahoo": ("mail.yahoo.com",),
    }
    wanted = hosts.get(provider.lower(), ("mail.google.com", "outlook.live.com", "outlook.office.com", "mail.yahoo.com"))
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(cdp_url, timeout=3000)
            target_page = None
            for ctx in browser.contexts:
                for pg in ctx.pages:
                    u = (pg.url or "").lower()
                    if any(h in u for h in wanted):
                        target_page = pg
                        break
                if target_page:
                    break
            if target_page is None:
                return {"ok": False, "reason": "no_webmail_tab", "messages": []}

            rows = target_page.evaluate(
                """(maxItems) => {
                    const out = [];
                    const sels = ['tr.zA', 'div[role="option"]', 'a[data-test-id="message-list-item"]', 'div[role="row"]'];
                    for (const sel of sels) {
                        const els = document.querySelectorAll(sel);
                        if (els.length === 0) continue;
                        for (const el of els) {
                            const txt = (el.innerText || '').replace(/\\s+/g, ' ').trim();
                            if (txt.length < 8) continue;
                            out.push(txt.slice(0, 180));
                            if (out.length >= maxItems) return out;
                        }
                    }
                    return out;
                }""",
                max_items,
            )
            safe_msgs = [sanitize_ui_text(str(r), dev_mode=False) for r in (rows or [])]
            return {
                "ok": len(safe_msgs) > 0,
                "method": "cdp_dom",
                "tab_url": target_page.url,
                "untrusted_messages": safe_msgs,
            }
    except Exception as exc:
        return {"ok": False, "reason": f"{type(exc).__name__}: {exc}", "messages": []}


# ----------------------- Option B: PIL + Local Vision + C++ UIA -----------------------

def capture_screen_png(max_width: int = 1280, dry_run: bool | None = None) -> dict[str, Any]:
    """Take an on-demand screenshot (never continuous background recording)."""
    bridge = get_automation_bridge()
    dr = bridge.is_dry_run(dry_run)
    if dr:
        log_automation_action("screen_capture", {}, "dry_run", dry_run=True)
        return {"ok": True, "dry_run": True, "path": "", "jpeg_b64": ""}
    try:
        from PIL import ImageGrab

        img = ImageGrab.grab()
        SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
        out_path = SCREENSHOT_DIR / f"screen_{int(time.time())}.png"
        img.save(str(out_path), format="PNG")

        w, h = img.size
        if w > max_width:
            nh = max(1, int(round(h * max_width / float(w))))
            img_small = img.resize((max_width, nh))
        else:
            img_small = img
        buf = io.BytesIO()
        img_small.convert("RGB").save(buf, format="JPEG", quality=80)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        log_automation_action("screen_capture", {"w": w, "h": h}, "ok", str(out_path.name))
        return {"ok": True, "path": str(out_path), "width": w, "height": h, "jpeg_b64": b64}
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def describe_screen_vision(
    question: str = "Briefly describe the active window and any YouTube videos or emails visible on screen.",
    dry_run: bool | None = None,
) -> dict[str, Any]:
    """Use local multimodal Ollama (`gemma4:e2b`) to inspect an on-demand screenshot."""
    bridge = get_automation_bridge()
    dr = bridge.is_dry_run(dry_run)
    if dr:
        log_automation_action("screen_vision", {"question": question[:80]}, "dry_run", dry_run=True)
        return {"ok": True, "dry_run": True, "description": "Dry-run: skipped screenshot and vision call."}

    cap = capture_screen_png(max_width=1024, dry_run=False)
    if not cap.get("ok") or not cap.get("jpeg_b64"):
        return {"ok": False, "error": cap.get("error", "Screenshot failed.")}

    cfg = load_config()
    ollama_url = str(cfg.get("network", {}).get("ollama_url", "http://127.0.0.1:11434")).rstrip("/")
    model = str(cfg.get("llm", {}).get("model", "gemma4:e2b"))
    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": f"{question} Answer in 1 to 2 short plain sentences.",
                "images": [cap["jpeg_b64"]],
            }
        ],
        "stream": False,
        "think": False,
        "options": {"num_ctx": 2048, "num_predict": 96, "temperature": 0.2},
    }
    try:
        import httpx

        r = httpx.post(f"{ollama_url}/api/chat", json=payload, timeout=25.0)
        r.raise_for_status()
        text = str(r.json().get("message", {}).get("content", "")).strip()
        return {"ok": bool(text), "description": text, "screenshot": cap["path"], "model": model}
    except Exception as exc:
        return {"ok": False, "screenshot": cap["path"], "error": f"{type(exc).__name__}: {exc}"}


def select_youtube_video_uia(
    index: int = 1,
    title_query: str = "",
    dry_run: bool | None = None,
) -> dict[str, Any]:
    """Option B fallback: inspect Edge/Chrome UI Automation links & click Nth video with C++ mouse."""
    bridge = get_automation_bridge()
    dr = bridge.is_dry_run(dry_run)
    if dr:
        log_automation_action("yt_uia_click", {"index": index, "query": title_query}, "dry_run", dry_run=True)
        return {"ok": True, "dry_run": True, "method": "uia_vision", "index": index, "query": title_query}

    if not bridge.available:
        return {"ok": False, "method": "uia_vision", "error": "C++ automation engine unavailable."}

    bridge.reset_abort()
    win_hit = ""
    raw_elems: list[dict[str, Any]] = []
    for title_hint in ("YouTube", "Microsoft Edge", "Google Chrome"):
        res = bridge.list_elements(title_hint, max_chars=16384)
        if res.get("ok") and res.get("elements"):
            win_hit = title_hint
            raw_elems = res["elements"]
            break
    if not raw_elems:
        return {"ok": False, "method": "uia_vision", "error": "No visible YouTube browser window found on screen."}

    candidates = _filter_uia_video_elements(raw_elems)
    chosen = _pick_video_candidate(candidates, index=index, title_query=title_query)
    if not chosen:
        return {"ok": False, "method": "uia_vision", "error": f"Could not find video #{index} in {win_hit}."}

    x1, y1, x2, y2 = chosen["rect"]
    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
    mv = bridge.move_mouse(cx, cy, duration_ms=260, dry_run=False)
    clk = bridge.click_element(win_hit, chosen["title"], move_ms=120, dry_run=False)
    ok = bool(mv.get("ok") and clk.get("ok"))
    log_automation_action("yt_uia_click", {"window": win_hit, "index": chosen["index"], "title": chosen["title"]}, "ok" if ok else "failed")
    return {"ok": ok, "method": "uia_vision", "window": win_hit, "selected": chosen, "error": clk.get("error", "")}


# ----------------------- Unified Smart Orchestrators -----------------------

def select_video_on_screen(
    index: int = 1,
    title_query: str = "",
    dry_run: bool | None = None,
) -> dict[str, Any]:
    """Try Option A (exact Playwright CDP DOM) first, then Option B (C++ UIA + smooth cursor click)."""
    bridge = get_automation_bridge()
    dr = bridge.is_dry_run(dry_run)
    if dr:
        return {"ok": True, "dry_run": True, "method": "hybrid", "index": index, "query": title_query}

    if cdp_is_available():
        r_dom = click_youtube_video_dom(index=index, title_query=title_query, dry_run=False)
        if r_dom.get("ok"):
            return r_dom

    r_uia = select_youtube_video_uia(index=index, title_query=title_query, dry_run=False)
    if r_uia.get("ok"):
        return r_uia

    return {
        "ok": False,
        "method": "hybrid",
        "error": (
            f"Could not pick video #{index} right now. Keep YouTube visible on screen, "
            "or launch Edge with scripts\\open_edge_cdp.ps1 for exact DOM selection."
        ),
    }


def read_webmail_smart(
    provider: str = "auto",
    dry_run: bool | None = None,
) -> dict[str, Any]:
    """Try Option A (open Webmail DOM via CDP) first, else Option B (on-demand local vision screenshot)."""
    bridge = get_automation_bridge()
    dr = bridge.is_dry_run(dry_run)
    if dr:
        return {"ok": True, "dry_run": True, "method": "hybrid", "provider": provider}

    if cdp_is_available():
        dom_res = read_webmail_dom(provider=provider, dry_run=False)
        if dom_res.get("ok"):
            return dom_res

    vis = describe_screen_vision(
        question="Read the visible email subjects and senders from the open webmail inbox briefly.",
        dry_run=False,
    )
    if vis.get("ok"):
        return {"ok": True, "method": "vision", "description": vis["description"], "screenshot": vis.get("screenshot")}
    return {"ok": False, "method": "hybrid", "error": vis.get("error", "Open a webmail tab first or run scripts\\open_edge_cdp.ps1.")}
