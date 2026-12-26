"""Web search, URL opening, YouTube search/play, and WhatsApp automation tools."""

from __future__ import annotations

import html
import re
import urllib.parse
import urllib.request
from typing import Any

from core.platform import is_windows, open_uri_or_path
from tools.windows_apps import _bring_win32_foreground


def _focus_hint_async(*hints: str) -> None:
    if not is_windows():
        return
    import threading
    import time

    def _job() -> None:
        for delay in (0.5, 1.1, 1.8):
            time.sleep(delay)
            for h in hints:
                if _bring_win32_foreground(h):
                    return

    threading.Thread(target=_job, daemon=True).start()


def open_url_safe(url: str) -> dict[str, Any]:
    u = url.strip()
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    res = open_uri_or_path(u)
    _focus_hint_async("chrome", "edge", "firefox")
    return {"opened_url": u, **res}


def search_web_ddg(query: str, max_results: int = 5) -> dict[str, Any]:
    """Fetch web search snippets via DuckDuckGo HTML endpoint as untrusted DATA."""
    url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": query})
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ORYON/1.0"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        body = resp.read().decode("utf-8", errors="replace")

    links = re.findall(
        r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
        body,
        flags=re.S,
    )
    snippets = re.findall(
        r'<a[^>]*class="result__snippet"[^>]*>(.*?)</a>|<div[^>]*class="result__snippet"[^>]*>(.*?)</div>',
        body,
        flags=re.S,
    )
    results: list[dict[str, str]] = []
    for idx, (href, title_raw) in enumerate(links[:max_results]):
        title = html.unescape(re.sub(r"<[^>]+>", "", title_raw)).strip()
        snip = ""
        if idx < len(snippets):
            s_raw = snippets[idx][0] or snippets[idx][1]
            snip = html.unescape(re.sub(r"<[^>]+>", "", s_raw)).strip()
        results.append({"title": title, "url": href, "snippet": snip})
    return {"query": query, "untrusted_results": results}


def youtube_search_or_play(query: str, play_first: bool = True) -> dict[str, Any]:
    """Search YouTube (or fetch trending/top first video) and open watch?v= directly in the foreground."""
    q = (query or "").strip()
    is_home_first = (
        not q
        or q.lower() in ("first video", "first", "trending", "latest", "top video", "video", "home", "youtube")
    )
    eff_query = "latest trending videos today" if is_home_first else q
    target_fetch = "https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": eff_query})
    if play_first:
        try:
            req = urllib.request.Request(
                target_fetch,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
                    "Accept-Language": "en-US,en;q=0.9",
                },
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                page = resp.read().decode("utf-8", errors="replace")
            # Parse YouTube videoRenderer blocks to skip Shorts, ads, and short preview clips (<60s)
            vid_id = None
            seen_ids: set[str] = set()
            for m in re.finditer(r'"videoRenderer":\{"videoId":"([A-Za-z0-9_-]{11})"(.*?)"navigationEndpoint"', page, flags=re.S):
                cand = m.group(1)
                if cand in seen_ids:
                    continue
                seen_ids.add(cand)
                blk = m.group(2)
                low_blk = blk.lower()
                if "/shorts/" in low_blk or "#shorts" in low_blk or "adbadge" in low_blk or "sponsored" in low_blk:
                    continue
                # Extract lengthText like "3:45" or "1:12:04" and prefer full original videos (>= 60s)
                mlen = re.search(r'"lengthText":\{[^}]*"simpleText":"(\d+(?::\d+){1,2})"', blk)
                if mlen:
                    parts = [int(x) for x in mlen.group(1).split(":")]
                    secs = sum(v * (60 ** idx) for idx, v in enumerate(reversed(parts)))
                    if secs < 60:
                        continue
                vid_id = cand
                break
            if not vid_id:
                ids = re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', page)
                vid_id = ids[0] if ids else None
            if vid_id:
                vid_url = f"https://www.youtube.com/watch?v={vid_id}&autoplay=1"
                op = open_uri_or_path(vid_url)
                _focus_hint_async("youtube", "chrome", "edge", "firefox")
                return {"mode": "play_first", "query": q or "home_first", "url": vid_url, "video_id": vid_id, **op}
        except Exception as exc:
            print(f"[YT] fetch warn ({target_fetch}): {exc}", flush=True)
    fallback_url = target_fetch
    op = open_uri_or_path(fallback_url)
    _focus_hint_async("youtube", "chrome", "edge", "firefox")
    return {"mode": "search_page", "query": q, "url": fallback_url, **op}


def whatsapp_open_desktop() -> dict[str, Any]:
    uri = "whatsapp:" if is_windows() else "https://web.whatsapp.com"
    op = open_uri_or_path(uri)
    _focus_hint_async("whatsapp", "chrome", "edge")
    return {"opened": uri, **op}


def whatsapp_send_via_desktop(recipient: str, message: str) -> dict[str, Any]:
    """Tier 2 confirmed action: pre-fills WhatsApp chat or desktop deep link."""
    # Never bypass confirmation; only invoked after Tier 2 gate approves!
    clean_phone = re.sub(r"[^0-9+]", "", recipient)
    scheme = "whatsapp://send" if is_windows() else "https://wa.me"
    if clean_phone.startswith("+") or (len(clean_phone) >= 10 and clean_phone.isdigit()):
        encoded = urllib.parse.quote(message)
        num = clean_phone.lstrip("+")
        uri = f"whatsapp://send?phone={num}&text={encoded}" if is_windows() else f"{scheme}/{num}?text={encoded}"
        op = open_uri_or_path(uri)
        _focus_hint_async("whatsapp", "chrome", "edge")
        return {"status": op.get("status", "unverified"), "recipient": recipient, "uri": uri, "detail": op}
    encoded = urllib.parse.quote(f"{recipient}: {message}")
    uri = f"whatsapp://send?text={encoded}" if is_windows() else f"https://web.whatsapp.com"
    op = open_uri_or_path(uri)
    _focus_hint_async("whatsapp", "chrome", "edge")
    return {"status": op.get("status", "unverified"), "recipient": recipient, "detail": op}
