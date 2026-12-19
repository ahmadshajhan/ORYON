"""Web search, URL opening, YouTube search/play, and WhatsApp automation tools."""

from __future__ import annotations

import html
import re
import urllib.parse
import urllib.request
from typing import Any

from core.platform import is_windows, open_uri_or_path


def open_url_safe(url: str) -> dict[str, Any]:
    u = url.strip()
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    res = open_uri_or_path(u)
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
    """Search YouTube and optionally open the first watch?v= result directly."""
    search_url = "https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": query})
    if play_first:
        try:
            req = urllib.request.Request(
                search_url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                page = resp.read().decode("utf-8", errors="replace")
            m = re.search(r'"videoId":"([A-Za-z0-9_-]{11})"', page)
            if m:
                vid_url = f"https://www.youtube.com/watch?v={m.group(1)}&autoplay=1"
                op = open_uri_or_path(vid_url)
                return {"mode": "play_first", "query": query, "url": vid_url, **op}
        except Exception:
            pass
    op = open_uri_or_path(search_url)
    return {"mode": "search_page", "query": query, "url": search_url, **op}


def whatsapp_open_desktop() -> dict[str, Any]:
    uri = "whatsapp:" if is_windows() else "https://web.whatsapp.com"
    op = open_uri_or_path(uri)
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
        return {"status": op.get("status", "unverified"), "recipient": recipient, "uri": uri, "detail": op}
    encoded = urllib.parse.quote(f"{recipient}: {message}")
    uri = f"whatsapp://send?text={encoded}" if is_windows() else f"https://web.whatsapp.com"
    op = open_uri_or_path(uri)
    return {"status": op.get("status", "unverified"), "recipient": recipient, "detail": op}
