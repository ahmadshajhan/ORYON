"""Web search, URL opening, YouTube search/play, and WhatsApp automation tools."""

from __future__ import annotations

import html
import os
import re
import urllib.parse
import urllib.request
from typing import Any


def open_url_safe(url: str) -> dict[str, Any]:
    u = url.strip()
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    os.startfile(u)
    return {"opened_url": u}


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
                os.startfile(vid_url)
                return {"mode": "play_first", "query": query, "url": vid_url}
        except Exception:
            pass
    os.startfile(search_url)
    return {"mode": "search_page", "query": query, "url": search_url}


def whatsapp_open_desktop() -> dict[str, Any]:
    os.startfile("whatsapp:")
    return {"opened": "whatsapp://"}


def whatsapp_send_via_desktop(recipient: str, message: str) -> dict[str, Any]:
    """Tier 2 confirmed action: pre-fills WhatsApp chat or desktop deep link."""
    # Never bypass confirmation; only invoked after Tier 2 gate approves!
    clean_phone = re.sub(r"[^0-9+]", "", recipient)
    if clean_phone.startswith("+") or (len(clean_phone) >= 10 and clean_phone.isdigit()):
        encoded = urllib.parse.quote(message)
        uri = f"whatsapp://send?phone={clean_phone.lstrip('+')}&text={encoded}"
        os.startfile(uri)
        return {"status": "opened_prefilled_chat", "recipient": recipient, "uri": uri}
    encoded = urllib.parse.quote(f"{recipient}: {message}")
    os.startfile(f"whatsapp://send?text={encoded}")
    return {"status": "opened_whatsapp_composer", "recipient": recipient}
