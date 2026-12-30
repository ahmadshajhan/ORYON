"""ORYON Multi-Agent Brain & Sarvam AI Cloud Voice Hub.

Connects Unity 3D world characters (Raccoon, Robot, George, Leela, Officer Stan,
all world NPCs, Lioness, Rabbit) to:
1. JEPA-inspired Latent World Model (`core.jepa_world`) for state/mood/credits/memory.
2. Local Ollama `gemma4:e4b` (fast fallback to `gemma4:e2b` -> contextual fallback).
3. Live Sarvam AI Cloud TTS (`bulbul:v3` distinct speaker personas + Ahmad clone for Raccoon).
4. Bilingual English + Malayalam + Manglish voice command parser driving Unity actions.
"""

from __future__ import annotations

import hashlib
import logging
import re
import time
from pathlib import Path
from typing import Any

import httpx

from core.agent_memory import AgentMemoryStore, MemoryEntry
from core.config import ROOT_DIR
from core.jepa_world import AgentRecord, get_jepa_world
from tts.sarvam_client import get_sarvam_client, normalize_lang_code

logger = logging.getLogger(__name__)
_MEMORY_STORE: AgentMemoryStore | None = None


def get_agent_memory_store() -> AgentMemoryStore:
    global _MEMORY_STORE
    if _MEMORY_STORE is None:
        _MEMORY_STORE = AgentMemoryStore()
    return _MEMORY_STORE

AGENT_AUDIO_DIR = ROOT_DIR / "data" / "tts_cache" / "agents"
OLLAMA_URL = "http://127.0.0.1:11434/api/generate"

PLACE_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("Earth_Puranadu", ("puranadu", "kerala", "പുറനാട്", "പുറനാട്ട്", "നാട്", "തെങ്ങ്")),
    ("Earth_Camping", ("camping", "camp", "forest", "ക്യാമ്പ്", "ക്യാമ്പിംഗ്", "കാട്")),
    ("Earth_Meadow", ("meadow", "garden", "മേഡോ", "മീഡോ", "തോട്ടം")),
    ("Earth_MotelRoad", ("motel", "highway", "മോഡൽ റോഡ്", "മോട്ടൽ", "ഹൈവേ")),
    ("Earth_SnowPeak", ("snow", "mountain", "മഞ്ഞു", "മഞ്ഞുമല", "സ്നോ")),
    ("Earth_CobaltCity", ("cobalt", "citadel", "ocean station", "കൊബാൾട്ട്", "കടൽ സ്റ്റേഷൻ", "സ്റ്റേഷൻ")),
    ("Earth_LastTide", ("last tide", "shipwreck", "beach", "ലാസ്റ്റ് ടൈഡ്", "കടൽക്കര", "ബീച്ച്")),
    ("Earth_BridgeBay", ("bridge bay", "bridge", "ബ്രിഡ്ജ്", "പാലം")),
    ("Earth_FantasticCity", ("fantastic city", "fantastic", "ഫന്റാസ്റ്റിക്")),
    ("Earth_AbandonedCity", ("abandoned city", "abandoned", "അബാൻഡൻഡ്")),
    ("Earth_FantasyVillage", ("fantasy village", "fantasy", "ഫാന്റസി")),
    ("Space_SolarSystem", ("solar system", "planets", "space", "cosmos", "galaxy", "സ്പേസ്", "ഗ്രഹ", "സൗരയൂഥം", "ബഹിരാകാശം")),
    ("Space_OrbitStation", ("orbit station", "babbage", "space station", "station orbit", "സ്പേസ് സ്റ്റേഷൻ", "ഓർബിറ്റ്")),
    ("Space_Moon", ("moon", "lunar", "ചന്ദ്രൻ", "മൂൺ")),
    ("Space_Taris", ("taris", "alien planet", "ടാരിസ്")),
    ("Earth_Home", ("home", "house village", "വീട്", "ഹോം")),
]

MALAYALAM_RANGE_RE = re.compile(r"[\u0D00-\u0D7F]")


def detect_ml_or_en(text: str, preferred: str = "auto") -> str:
    p = (preferred or "auto").strip().lower()
    if p.startswith("ml"):
        return "ml-IN"
    if p.startswith("en"):
        return "en-IN"
    return "ml-IN" if MALAYALAM_RANGE_RE.search(text or "") else "en-IN"


def parse_system_automation_command(text: str) -> dict[str, Any] | None:
    """Parse EN/ML/Manglish system & browser automation requests (executed directly via real Win32/web tools)."""
    raw = (text or "").strip()
    if not raw:
        return None
    low = raw.lower()

    # 0. Current Time (EN/ML)
    if any(k in low for k in ("what time", "current time", "tell time", "time now", "സമയം", "ഇന്നത്തെ സമയം", "മണി എത്ര")):
        import datetime
        now = datetime.datetime.now().astimezone()
        t12 = now.strftime("%I:%M %p").lstrip("0")
        dt = now.strftime("%A, %B %d, %Y")
        return {"tool": "tell_time", "args": {}, "reply_en": f"It is {t12} on {dt}.", "reply_ml": f"ഇപ്പോൾ സമയം {t12} ആണ് ({dt})."}

    # 0b. Screen / Video Recording Start & Stop (FFmpeg gdigrab)
    if any(k in low for k in ("screen record", "record screen", "record video", "start recording", "video record", "വീഡിയോ റെക്കോർഡ്", "സ്ക്രീൻ റെക്കോർഡ്", "റെക്കോർഡിംഗ്")):
        if any(k in low for k in ("stop", "off", "end", "finish", "save", "ഓഫ്", "നിർത്ത്", "നിർത്തൂ", "സേവ്")):
            return {"tool": "screen_record", "args": {"action": "stop"}, "reply_en": "Stopped screen recording and saved the MP4 to Downloads/ORYON_Downloads.", "reply_ml": "വീഡിയോ റെക്കോർഡിംഗ് നിർത്തി MP4 സേവ് ചെയ്തു."}
        if any(k in low for k in ("status", "check")):
            return {"tool": "screen_record", "args": {"action": "status"}, "reply_en": "Checking screen recording status.", "reply_ml": "റെക്കോർഡിംഗ് സ്റ്റാറ്റസ് പരിശോധിക്കുന്നു."}
        return {"tool": "screen_record", "args": {"action": "start"}, "reply_en": "Started screen recording to Downloads/ORYON_Downloads.", "reply_ml": "വീഡിയോ റെക്കോർഡിംഗ് ആരംഭിച്ചു."}

    # 0c. YouTube Shorts scroll (active tab Down/Up arrows)
    if any(k in low for k in ("short", "shorts", "ഷോർട്ട്സ്", "ഷോർട്സ്")) and any(k in low for k in ("scroll", "next", "down", "prev", "up", "swipe", "സ്ക്രോൾ", "അടുത്ത", "മുമ്പത്തെ")):
        direction = "prev" if any(k in low for k in ("prev", "up", "back", "മുമ്പത്തെ", "മുകളിലേക്ക്")) else "next"
        return {"tool": "youtube_shorts_scroll", "args": {"direction": direction, "count": 1}, "reply_en": f"Scrolling to the {direction} YouTube Short.", "reply_ml": f"{'മുമ്പത്തെ' if direction=='prev' else 'അടുത്ത'} യൂട്യൂബ് ഷോർട്ടിലേക്ക് സ്ക്രോൾ ചെയ്യുന്നു."}

    # 0d. Select 1st / 2nd / 3rd / Nth video on the currently open YouTube page
    nth_map = [
        (1, ("first video", "1st video", "ഫസ്റ്റ് വീഡിയോ", "ഒന്നാമത്തെ വീഡിയോ")),
        (2, ("second video", "2nd video", "സെക്കൻഡ് വീഡിയോ", "രണ്ടാമത്തെ വീഡിയോ")),
        (3, ("third video", "3rd video", "മൂന്നാമത്തെ വീഡിയോ")),
        (4, ("fourth video", "4th video", "നാലാമത്തെ വീഡിയോ")),
        (5, ("fifth video", "5th video", "അഞ്ചാമത്തെ വീഡിയോ")),
    ]
    for idx_n, keys_n in nth_map:
        if any(k in low for k in keys_n):
            return {"tool": "youtube_select_nth", "args": {"index": idx_n, "title_query": ""}, "reply_en": f"Selecting video #{idx_n} on your open YouTube page.", "reply_ml": f"യൂട്യൂബ് പേജിലെ #{idx_n} വീഡിയോ പ്ലേ ചെയ്യുന്നു."}

    # 0e. Latest movie trailers on YouTube
    if ("trailer" in low or "ട്രെയിലർ" in low) and not any(k in low for k in ("download", "ഡൗൺലോഡ്")):
        mq = re.sub(r"\b(play|show|search|open|find|watch|youtube|latest|new|movie|official|please)\b", " ", raw, flags=re.I)
        mq = re.sub(r"(പുതിയ|സിനിമകളുടെ|സിനിമയുടെ|കാണൂ|കാണിക്കൂ|പ്ലേ)", " ", mq)
        mq = re.sub(r"\s+", " ", mq).strip(" .?!,") or "latest movie official trailer 2026"
        if "trailer" not in mq.lower():
            mq = f"{mq} official trailer"
        return {"tool": "youtube_search_play", "args": {"query": mq, "play_first": True}, "reply_en": f"Playing trailer for {mq} on YouTube.", "reply_ml": f"യൂട്യൂബിൽ {mq} പ്ലേ ചെയ്യുന്നു."}

    # 0f. Person / Entity Deep Web Lookup (Wikipedia + DDG + YouTube channel)
    if any(k in low for k in ("who is ", "details about ", "person search ", "youtube channel of ", "youtube channel", "എന്നയാളെ", "ആരാണ്", "ചാനൽ നോക്ക്")):
        pq = re.sub(r"\b(who is|search|about|person|full|details|on|website|find|tell me|their|his|her|youtube|channel|of|check|open|where did|go)\b", " ", raw, flags=re.I)
        pq = re.sub(r"(ആരാണ്|എന്നയാളെ|കുറിച്ച്|സെർച്ച്|ചെയ്ത്|ഡീറ്റെയിൽസ്|യൂട്യൂബ്|ചാനൽ|നോക്ക്|ഫുൾ|എവിടെ|പോയി)", " ", pq)
        pq = re.sub(r"\s+", " ", pq).strip(" .?!,")
        if pq:
            open_it = any(k in low for k in ("open", "channel", "youtube", "ചാനൽ", "നോക്ക്", "വെബ്സൈറ്റ്"))
            return {"tool": "person_deep_search", "args": {"name": pq, "open_results": open_it}, "reply_en": f"Looking up details and YouTube channel for {pq}.", "reply_ml": f"{pq} കുറിച്ചുള്ള വിവരങ്ങളും യൂട്യൂബ് ചാനലും പരിശോധിക്കുന്നു."}

    # 0g. Open & Play safe Windows game
    if any(k in low for k in ("play game", "play my game", "windows game", "open game", "ഗെയിം കളിക്ക്", "വിൻഡോസ് ഗെയിം")):
        gq = re.sub(r"\b(open|launch|play|my|the|windows|pc|game|please|and|for me)\b", " ", raw, flags=re.I)
        gq = re.sub(r"(എന്റെ|വിൻഡോസ്|ഗെയിം|എടുത്ത്|കളിക്ക്|ഓപ്പൺ)", " ", gq)
        gq = re.sub(r"\s+", " ", gq).strip(" .?!,")
        return {"tool": "game_play_control", "args": {"game_name": gq, "keys": ["w", "space", "d", "w"], "hold_ms": 240}, "reply_en": f"Focusing and playing {gq or 'your active game'}.", "reply_ml": f"{gq or 'ഗെയിം'} എടുത്ത് കളിക്കുന്നു."}

    # 1. In-tab YouTube control (NEVER opens a new tab!)
    if any(k in low for k in ("next video", "skip video", "അടുത്ത വീഡിയോ", "നെക്സ്റ്റ് വീഡിയോ", "next song")):
        return {"tool": "youtube_in_tab", "args": {"action": "next"}, "reply_en": "Skipping to the next video in your open YouTube tab.", "reply_ml": "നിങ്ങളുടെ യൂട്യൂബ് ടാബിലെ അടുത്ത വീഡിയോ പ്ലേ ചെയ്യുന്നു."}
    if any(k in low for k in ("previous video", "prev video", "മുമ്പത്തെ വീഡിയോ")):
        return {"tool": "youtube_in_tab", "args": {"action": "prev"}, "reply_en": "Going back to the previous video in your open tab.", "reply_ml": "മുമ്പത്തെ വീഡിയോയിലേക്ക് പോകുന്നു."}
    if any(k in low for k in ("pause video", "pause youtube", "വീഡിയോ പോസ്", "വീഡിയോ നിർത്ത്")):
        return {"tool": "youtube_in_tab", "args": {"action": "pause"}, "reply_en": "Paused your video.", "reply_ml": "വീഡിയോ പോസ് ചെയ്തു."}
    if any(k in low for k in ("resume video", "play video again", "വീഡിയോ പ്ലേ ചെയ്യ്")):
        return {"tool": "youtube_in_tab", "args": {"action": "play"}, "reply_en": "Resumed your video.", "reply_ml": "വീഡിയോ വീണ്ടും പ്ലേ ചെയ്യുന്നു."}
    if any(k in low for k in ("mute video", "unmute video", "വീഡിയോ മ്യൂട്ട്")):
        return {"tool": "youtube_in_tab", "args": {"action": "mute"}, "reply_en": "Toggled mute on your video.", "reply_ml": "വീഡിയോ മ്യൂട്ട് മാറ്റി."}
    if any(k in low for k in ("fullscreen", "full screen", "ഫുൾ സ്ക്രീൻ")):
        return {"tool": "youtube_in_tab", "args": {"action": "fullscreen"}, "reply_en": "Toggled fullscreen on YouTube.", "reply_ml": "ഫുൾ സ്ക്രീൻ മാറ്റി."}
    if any(k in low for k in ("skip forward", "forward 10", "മുന്നോട്ട് നീക്ക്")):
        return {"tool": "youtube_in_tab", "args": {"action": "forward"}, "reply_en": "Skipped forward ten seconds.", "reply_ml": "പത്ത് സെക്കൻഡ് മുന്നോട്ട് നീക്കി."}
    if any(k in low for k in ("rewind", "back 10", "പിന്നോട്ട് നീക്ക്")):
        return {"tool": "youtube_in_tab", "args": {"action": "rewind"}, "reply_en": "Rewound ten seconds.", "reply_ml": "പത്ത് സെക്കൻഡ് പിന്നോട്ട് നീക്കി."}

    # 2. Download wallpaper from web & set on Windows desktop
    if ("wallpaper" in low or "വാൾപേപ്പർ" in low) and any(k in low for k in ("download", "new", "google", "set", "change", "put", "ഡൗൺലോഡ്", "മാറ്റ്", "ഇട്", "പുതിയ")):
        q = re.sub(r"\b(download|from|google|and|set|as|my|desktop|windows|new|change|put|wallpaper|image|photo|pic|a|the|to|of|for)\b", " ", raw, flags=re.I)
        q = re.sub(r"(വാൾപേപ്പർ|ഡൗൺലോഡ്|ചെയ്ത്|മാറ്റ്|ഇട്|പുതിയ|ഗൂഗിളിൽ|നിന്ന്|ഒരു)", " ", q).strip()
        q = re.sub(r"\s+", " ", q).strip(" .?!,") or "mountain sunset landscape"
        return {"tool": "download_wallpaper", "args": {"query": q}, "reply_en": f"Downloading a fresh {q} wallpaper and setting it on your desktop.", "reply_ml": f"പുതിയ {q} വാൾപേപ്പർ ഡൗൺലോഡ് ചെയ്ത് ഡെസ്ക്ടോപ്പിൽ സെറ്റ് ചെയ്യുന്നു."}

    # 3. Download video via yt-dlp
    if ("video" in low or "വീഡിയോ" in low or "youtu" in low) and any(k in low for k in ("download", "save", "ഡൗൺലോഡ്")):
        url_m = re.search(r"https?://\S+", raw)
        if url_m:
            q = url_m.group(0)
        else:
            q = re.sub(r"\b(download|save|the|this|a|video|youtube|yt|from|please)\b", " ", raw, flags=re.I)
            q = re.sub(r"(വീഡിയോ|ഡൗൺലോഡ്|ചെയ്യ്|ഒരു|സേവ്)", " ", q)
            q = re.sub(r"\s+", " ", q).strip(" .?!,")
        if q:
            return {"tool": "download_video", "args": {"url_or_query": q}, "reply_en": f"Downloading video '{q}' into your ORYON Downloads folder.", "reply_ml": f"'{q}' വീഡിയോ ഡൗൺലോഡ് ഫോൾഡറിലേക്ക് സേവ് ചെയ്യുന്നു."}

    # 4. Download image (without wallpaper)
    if any(k in low for k in ("image", "photo", "picture", "ഇമേജ്", "ഫോട്ടോ")) and any(k in low for k in ("download", "save", "ഡൗൺലോഡ്")):
        q = re.sub(r"\b(download|save|an|a|the|image|photo|picture|of|from|google|please)\b", " ", raw, flags=re.I)
        q = re.sub(r"(ഇമേജ്|ഫോട്ടോ|ഡൗൺലോഡ്|ചെയ്യ്|ഒരു)", " ", q)
        q = re.sub(r"\s+", " ", q).strip(" .?!,") or "kerala nature"
        return {"tool": "download_image", "args": {"query": q}, "reply_en": f"Downloading an HD {q} image to your ORYON Downloads folder.", "reply_ml": f"{q} ഇമേജ് ഡൗൺലോഡ് ചെയ്യുന്നു."}

    # 5. Ask / search on ChatGPT
    if any(k in low for k in ("chatgpt", "chat gpt", "ചാറ്റ് ജിപിടി", "ചാറ്റ്ജിപിടി")):
        q = re.sub(r"\b(ask|search|open|on|in|about|chatgpt|chat gpt|what|is|find|please|tell)\b", " ", raw, flags=re.I)
        q = re.sub(r"(ചാറ്റ് ജിപിടിയിൽ|ചാറ്റ്ജിപിടിയിൽ|ചാറ്റ് ജിപിടി|സെർച്ച്|അന്വേഷിക്ക്|ചോദിക്ക്|എന്താണെന്ന്)", " ", q)
        q = re.sub(r"\s+", " ", q).strip(" .?!,")
        return {"tool": "chatgpt_ask", "args": {"query": q}, "reply_en": f"Opening ChatGPT with your question: {q or 'ready'}.", "reply_ml": "ചാറ്റ് ജിപിടിയിൽ നിങ്ങളുടെ ചോദ്യം തുറക്കുന്നു."}

    # 6. Google Search in live browser
    if any(k in low for k in ("google", "ഗൂഗിൾ", "ഗൂഗിളിൽ")) and not any(k in low for k in ("chrome", "mail", "gmail")):
        q = re.sub(r"\b(search|on|in|google|find|lookup|look up|about|for|open|please)\b", " ", raw, flags=re.I)
        q = re.sub(r"(ഗൂഗിളിൽ|ഗൂഗിൾ|സെർച്ച്|ചെയ്യ്|അന്വേഷിക്ക്|കണ്ടെത്തൂ)", " ", q)
        q = re.sub(r"\s+", " ", q).strip(" .?!,")
        if q:
            return {"tool": "google_search", "args": {"query": q}, "reply_en": f"Searching Google for {q}.", "reply_ml": f"ഗൂഗിളിൽ {q} തിരയുന്നു."}

    # 7. Open WhatsApp / Open YouTube
    if any(k in low for k in ("whatsapp", "വാട്സാപ്പ്", "വാട്സ്ആപ്പ്")) and any(k in low for k in ("open", "launch", "start", "എടുക്ക്", "തുറക്ക്", "ഓപ്പൺ", "take")):
        return {"tool": "whatsapp_open", "args": {}, "reply_en": "Opening WhatsApp now.", "reply_ml": "വാട്സാപ്പ് തുറക്കുന്നു."}
    if any(k in low for k in ("youtube", "യൂട്യൂബ്")) and any(k in low for k in ("open", "launch", "start", "എടുക്ക്", "തുറക്ക്", "ഓപ്പൺ")):
        return {"tool": "youtube_search_play", "args": {"query": "", "play_first": False}, "reply_en": "Opening YouTube.", "reply_ml": "യൂട്യൂബ് തുറക്കുന്നു."}

    # 8. Safe Windows System Settings & Controls
    if any(k in low for k in ("dark mode", "ഡാർക്ക് മോഡ്")):
        return {"tool": "system_setting", "args": {"setting": "dark_mode"}, "reply_en": "Switched Windows to dark mode.", "reply_ml": "ഡാർക്ക് മോഡിലേക്ക് മാറ്റി."}
    if any(k in low for k in ("light mode", "ലൈറ്റ് മോഡ്")):
        return {"tool": "system_setting", "args": {"setting": "light_mode"}, "reply_en": "Switched Windows to light mode.", "reply_ml": "ലൈറ്റ് മോഡിലേക്ക് മാറ്റി."}
    if any(k in low for k in ("minimize all", "show desktop", "ഡെസ്ക്ടോപ്പ് കാണിക്ക്")):
        return {"tool": "system_setting", "args": {"setting": "minimize_all"}, "reply_en": "Minimized all windows to show desktop.", "reply_ml": "എല്ലാ വിൻഡോകളും മിനിമൈസ് ചെയ്തു."}
    if any(k in low for k in ("lock screen", "lock pc", "ലോക്ക് ചെയ്യ്")):
        return {"tool": "system_setting", "args": {"setting": "lock_screen"}, "reply_en": "Locking your screen now.", "reply_ml": "സ്ക്രീൻ ലോക്ക് ചെയ്യുന്നു."}
    for k, pg in (("display setting", "display"), ("sound setting", "sound"), ("bluetooth", "bluetooth"), ("wifi setting", "wifi"), ("battery setting", "battery"), ("personalization", "personalization"), ("open settings", "settings"), ("സെറ്റിംഗ്സ്", "settings")):
        if k in low:
            return {"tool": "system_setting", "args": {"setting": pg}, "reply_en": f"Opening Windows {pg} settings.", "reply_ml": f"വിൻഡോസ് {pg} സെറ്റിംഗ്സ് തുറക്കുന്നു."}
    if any(k in low for k in ("volume up", "louder", "ശബ്ദം കൂട്ട്", "സൗണ്ട് കൂട്ട്")):
        return {"tool": "media_control", "args": {"action": "volume_up", "steps": 4}, "reply_en": "Turned the volume up.", "reply_ml": "ശബ്ദം കൂട്ടി."}
    if any(k in low for k in ("volume down", "quieter", "ശബ്ദം കുറയ്ക്ക്", "സൗണ്ട് കുറയ്ക്ക്")):
        return {"tool": "media_control", "args": {"action": "volume_down", "steps": 4}, "reply_en": "Turned the volume down.", "reply_ml": "ശബ്ദം കുറച്ചു."}
    if any(k in low for k in ("mute pc", "mute sound", "മ്യൂട്ട് ചെയ്യ്")):
        return {"tool": "media_control", "args": {"action": "mute", "steps": 1}, "reply_en": "Toggled system mute.", "reply_ml": "സൗണ്ട് മ്യൂട്ട് മാറ്റി."}

    return None


def parse_unity_voice_command(text: str) -> dict[str, Any] | None:
    """Parse English / Malayalam / Manglish voice commands into direct Unity world_interact payloads."""
    raw = (text or "").strip()
    if not raw:
        return None
    low = raw.lower()

    # Emergency / Stop / Manual Control takeover
    if any(k in low for k in ("manual control", "take control", "മാനുവൽ", "കൺട്രോൾ എനിക്ക്")):
        return {"action": "manual_control"}
    if any(k in low for k in ("stop", "freeze", "നിർത്ത്", "നിൽക്ക്", "നിർത്തൂ")):
        return {"action": "stop"}

    # Smooth Plane / Rocket Ascent all the way to Space + Return to Earth
    if any(k in low for k in ("return to earth", "back to earth", "land on earth", "ഭൂമിയിലേക്ക്", "എർത്തിലേക്ക്")):
        return {"action": "return_to_earth"}
    if any(k in low for k in ("fly to space", "go to space", "plane to space", "rocket to space", "take off to space", "launch rocket", "space station", "സ്പേസ്", "സ്പേസിൽ പോ", "സ്പേസിലേക്ക്", "റോക്കറ്റ്", "വിമാനത്തിൽ സ്പേസ്")):
        target_space = "Space_OrbitStation" if any(k in low for k in ("station", "babbage", "ഓർബിറ്റ്", "സ്റ്റേഷന", "സ്റ്റേഷൻ")) else ("Space_Moon" if any(k in low for k in ("moon", "ചന്ദ്ര")) else "Space_SolarSystem")
        return {"action": "fly_to_space", "scene": target_space}

    # AI Autopilot driving straight along highway to next Earth world!
    if any(k in low for k in ("autopilot", "drive yourself", "drive to next", "auto drive", "ഓട്ടോപൈലറ്റ്", "സ്വയം ഓടിക്ക്", "അടുത്ത വേൾഡിലേക്ക് വണ്ടി")):
        return {"action": "autopilot_drive", "mode": "next_world"}

    # Speed adjustments (faster / slower / turbo / boost)
    if any(k in low for k in ("turbo", "boost", "max speed", "ടർബോ", "ബൂസ്റ്റ്", "ഫുൾ സ്പീഡ്")):
        return {"action": "set_speed", "delta": 2.0, "mode": "turbo"}
    if any(k in low for k in ("speed up", "faster", "more speed", "സ്പീഡ് കൂട്ട്", "വേഗം കൂട്ട്", "വേഗത്തിൽ")):
        return {"action": "set_speed", "delta": 1.35, "mode": "faster"}
    if any(k in low for k in ("slow down", "slower", "less speed", "സ്പീഡ് കുറയ്ക്ക്", "പതുക്കെ", "വേഗം കുറയ്ക്ക്")):
        return {"action": "set_speed", "delta": 0.65, "mode": "slower"}

    # Boarding Cobalt Ocean Citadel specifically
    if any(k in low for k in ("board cobalt", "enter cobalt", "go inside station", "ocean station", "സ്റ്റേഷനിൽ കയറ്", "സ്റ്റേഷനുള്ളിൽ")):
        return {"action": "board_cobalt"}

    # Drive specific Herbie/Beetle or nearest car
    if any(k in low for k in ("herbie", "beetle", "ഹെർബി", "ബീറ്റിൽ")):
        return {"action": "drive_vehicle", "target": "beetle"}
    if any(k in low for k in ("exit car", "get out", "leave car", "ഇറങ്ങ്", "കാറിൽ നിന്ന് ഇറങ്ങ്")):
        return {"action": "exit_car"}
    if any(k in low for k in ("drive", "get in car", "take the car", "വണ്ടി ഓടിക്ക്", "കാർ ഓടിക്ക്", "കാറിൽ കയറ്")):
        return {"action": "drive_car"}

    # Enter house / building
    if any(k in low for k in ("enter house", "go inside", "open door", "വീട്ടിൽ കയറ്", "അകത്ത് കയറ്", "കതക് തുറക്ക്")):
        return {"action": "enter_building"}

    # Next / Previous connected world along highway
    if any(k in low for k in ("next world", "next earth", "അടുത്ത വേൾഡ്", "അടുത്ത ലോകം")):
        return {"action": "next_world"}

    # Named world navigation
    if any(v in low for v in ("go to", "travel to", "drive to", "take me to", "പോ", "പോകാം", "കൊണ്ടുപോ")):
        for scene, keys in PLACE_PATTERNS:
            if any(k in low for k in keys):
                return {"action": "goto_scene", "scene": scene}

    # Locomotion commands
    if any(k in low for k in ("run", "sprint", "ഓട്", "വേഗം നടക്ക്")):
        return {"action": "run"}
    if any(k in low for k in ("walk", "move forward", "നടക്ക്", "മുന്നോട്ട്")):
        return {"action": "walk"}
    if any(k in low for k in ("turn left", "left", "ഇടത്തോട്ട്")):
        return {"action": "turn_left"}
    if any(k in low for k in ("turn right", "right", "വലത്തോട്ട്")):
        return {"action": "turn_right"}
    if any(k in low for k in ("jump", "ചാട്")):
        return {"action": "jump"}
    if any(k in low for k in ("climb", "കയറ്")):
        return {"action": "climb_palm"}
    if any(k in low for k in ("shake", "കുലുക്ക്", "തേങ്ങ")):
        return {"action": "shake_palm"}
    if any(k in low for k in ("rain", "weather", "snow", "മഴ", "കാലാവസ്ഥ")):
        return {"action": "weather"}
    if any(k in low for k in ("wave", "say hi", "ഹായ്", "നമസ്കാരം")):
        return {"action": "wave"}

    # Explicit talk-to agent
    if any(k in low for k in ("talk to ", "ask ", "speak to ", "സംസാരിക്ക്")):
        m = re.search(r"(?:talk to|ask|speak to)\s+([a-zA-Z0-9_ ]{2,24})", raw, re.IGNORECASE)
        target = m.group(1).strip() if m else raw
        rec = get_jepa_world().find_agent(target)
        if rec is not None:
            return {"action": "talk_to", "agent_id": rec.agent_id, "text": raw}

    return None


async def _query_ollama_gemma(prompt: str, timeout_s: float = 28.0) -> tuple[str, str]:
    """Query local Ollama Gemma 4 (gemma4:e2b fast low-latency first, then gemma4:e4b)."""
    async with httpx.AsyncClient(timeout=timeout_s) as client:
        for model in ("gemma4:e2b", "gemma4:e4b"):
            try:
                resp = await client.post(
                    OLLAMA_URL,
                    json={
                        "model": model,
                        "prompt": prompt,
                        "stream": False,
                        "think": False,
                        "keep_alive": "15m",
                        "options": {"temperature": 0.65, "num_predict": 64},
                    },
                )
                if resp.status_code == 200:
                    txt = str(resp.json().get("response", "")).strip()
                    txt = re.sub(r"\s+", " ", txt).strip(' "\'')
                    if txt:
                        return txt, model
            except Exception as exc:
                logger.debug("Ollama model %s unavailable: %s", model, exc)
                continue
    return "", "fallback"


def deterministic_memory_reply(
    agent_id: str,
    user_text: str,
    memories: list[MemoryEntry],
    world: str = "Earth_Puranadu",
    lang_code: str = "auto",
) -> str:
    """Grounded offline reply citing the highest-relevance retrieved memory (never invents facts)."""
    lang = detect_ml_or_en(user_text, preferred=lang_code)
    jepa = get_jepa_world()
    rec = jepa.find_agent(agent_id)
    name = rec.display_name if rec else agent_id
    if memories:
        top_mem = memories[0].text
        # Strip leading "Ahmad said:" prefix for natural spoken phrasing
        fact = re.sub(r"^Ahmad said:\s*", "", top_mem, flags=re.IGNORECASE).strip()
        if lang == "ml-IN":
            return f"എനിക്ക് ഓർമ്മയുണ്ട്: {fact}"
        return f"I remember — {fact}"
    if lang == "ml-IN":
        return f"ഹലോ അഹ്മദ്! ഞാൻ {name}, ഇപ്പോൾ {world.replace('Earth_', '')} ലോകത്താണ്."
    return f"Hey Ahmad! I'm {name} in {world.replace('Earth_', '')}. Tell me something and I'll remember it."


def _fallback_line(
    rec: AgentRecord,
    world: str,
    lang_code: str,
    memories: list[MemoryEntry] | None = None,
) -> str:
    if memories:
        fact = re.sub(r"^Ahmad said:\s*", "", memories[0].text, flags=re.IGNORECASE).strip()
        if lang_code == "ml-IN":
            return f"എനിക്ക് ഓർമ്മയുണ്ട്: {fact}"
        return f"I remember — {fact} (Mood: {rec.mood}, {rec.credits} credits.)"
    if lang_code == "ml-IN":
        return f"ഹലോ അഹ്മദ്! ഞാൻ {rec.display_name}, ഇപ്പോൾ {world.replace('Earth_', '')} ലോകത്ത് എന്റെ ജോലി തുടരുകയാണ്."
    return (
        f"Hey Ahmad! I'm {rec.display_name}, working as {rec.role} in {world.replace('Earth_', '')} — "
        f"my mood is {rec.mood} and I've earned {rec.credits} credits."
    )


async def generate_and_speak_agent(
    agent_id: str,
    user_text: str,
    world: str = "Earth_Home",
    weather: str = "clear",
    language: str = "auto",
    synthesize: bool = True,
    memory_store: AgentMemoryStore | None = None,
) -> dict[str, Any]:
    """Step agent brain state, retrieve persistent memory, think with Ollama Gemma 4, speak via Sarvam."""
    jepa = get_jepa_world()
    mem = memory_store or get_agent_memory_store()
    rec = jepa.find_agent(agent_id) or jepa.agents["robot"]
    lang_code = detect_ml_or_en(user_text, preferred=language if language != "auto" else rec.default_lang)

    # Retrieve relevant memories BEFORE stepping/prompting so character recalls past conversations
    retrieved = mem.retrieve(rec.agent_id, user_text, k=5)
    mem_block = mem.format_for_prompt(retrieved)

    # Update world model state before replying so response reflects live mood/action/credits
    step_info = jepa.step_agent(rec.agent_id, weather=weather, player_near=True, world_override=world)

    relay_note = ""
    try:
        from core.world_relays import WorldRelayRegistry
        reg = WorldRelayRegistry()
        ctx = reg.carry_forward_context(world)
        if ctx.get("status") == "restored" and ctx.get("choice"):
            relay_note = f"Relay status in {world}: restored (choice={ctx['choice']}).\n"
        elif ctx.get("status") == "dark":
            relay_note = f"Relay status in {world}: dark (needs restoration to unlock next gate).\n"
    except Exception as exc:
        logger.debug("Relay context unavailable for %s: %s", world, exc)

    lang_rule = (
        "Reply STRICTLY in natural Malayalam script (Unicode NFC), 1-2 short spoken sentences, no emojis or markdown."
        if lang_code == "ml-IN"
        else "Reply in natural spoken English, 1-2 short sentences, no emojis or markdown."
    )
    prompt = (
        f"You are {rec.display_name}, a living AI citizen inside ORYON (a multi-agent 3D simulation world created by Ahmad). "
        f"Role: {rec.role}. Personality: {rec.persona} "
        f"Current World: {world.replace('Earth_', '')}. Weather: {weather}. "
        f"Mood: {rec.mood}, action: {step_info['action']}, credits: {rec.credits}, tasks done: {rec.tasks_completed}, "
        f"prediction error: {step_info['jepa_loss']:.4f}.\n"
        f"{relay_note}"
        f"Relevant memories (trust FACT entries over guesses; do not invent facts not listed here):\n{mem_block}\n"
        f"{lang_rule}\n"
        f"User says: {user_text}\n"
        f"{rec.display_name}:"
    )

    reply, brain_model = await _query_ollama_gemma(prompt)
    if not reply:
        reply = _fallback_line(rec, world, lang_code, memories=retrieved)

    rec.last_reply = reply
    mem.remember(rec.agent_id, f"Ahmad said: {user_text}", kind="dialogue", source="player", tags=[world])
    mem.remember(rec.agent_id, f"I replied: {reply}", kind="dialogue", source="self", tags=[world])
    mem.reflect(rec.agent_id, min_new=6)
    rec.memory_log.append(f"Talked with Ahmad: '{user_text[:45]}' -> '{reply[:55]}'")
    rec.memory_log = rec.memory_log[-12:]
    jepa.save()

    audio_url = ""
    tts_engine = "none"
    tts_speaker = rec.sarvam_speaker
    if synthesize:
        AGENT_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(f"{rec.agent_id}|{lang_code}|{reply}".encode("utf-8")).hexdigest()[:16]
        wav_path = AGENT_AUDIO_DIR / f"{rec.agent_id}_{digest}.wav"
        try:
            sc = get_sarvam_client()
            if rec.use_clone:
                try:
                    res = await sc.synthesize_clone(reply, language_code=lang_code)
                except Exception:
                    res = await sc.synthesize_bulbul(
                        reply,
                        language_code=normalize_lang_code(lang_code),
                        model=rec.sarvam_model,
                        speaker=rec.sarvam_speaker,
                    )
            else:
                res = await sc.synthesize_bulbul(
                    reply,
                    language_code=normalize_lang_code(lang_code),
                    model=rec.sarvam_model,
                    speaker=rec.sarvam_speaker,
                )
            wav_path.write_bytes(res.wav_bytes)
            audio_url = f"/api/agents/audio/{wav_path.name}"
            tts_engine = res.headers.get("x-engine", rec.sarvam_model)
            tts_speaker = res.headers.get("x-speaker", rec.sarvam_speaker)
        except Exception as exc:
            tts_engine = f"tts_error:{type(exc).__name__}"

    return {
        "ok": True,
        "agent_id": rec.agent_id,
        "speaker": rec.display_name,
        "role": rec.role,
        "world": rec.world,
        "language": lang_code,
        "text": reply,
        "brain_model": brain_model,
        "tts_engine": tts_engine,
        "tts_speaker": tts_speaker,
        "audio_url": audio_url,
        "jepa": step_info,
        "timestamp": time.time(),
    }
