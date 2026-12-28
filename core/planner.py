"""ORYON Phase 2 Free-Form Bilingual Intent Parser & Multi-Step Action Planner.

Design goals:
- Understands free-form, non-native English, Manglish, and Malayalam without brittle
  full-phrase matching (concept/synonym scoring + typo/ASR repair + slot extraction).
- Splits compound multi-step commands cleanly into ordered PlanSteps while preserving
  clause payloads (search queries, filenames, code snippets, message bodies).
- Detects standalone "stop" / "cancel" immediately to halt active speech/plans/tasks.
- Asks a short, specific clarifying question ONLY when a command is truly missing a
  required slot or target (never generic "Could you clarify?").
- Declares a single Action Catalog reused by the local LLM JSON planner fallback.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from core.memory import nfc


@dataclass
class PlanStep:
    id: int
    action: str
    args: dict[str, Any] = field(default_factory=dict)
    label: str = ""
    status: str = "pending"  # pending | running | done | cancelled | blocked | error
    tier: int = 0
    requires_confirm: bool = False
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "action": self.action,
            "args": self.args,
            "label": self.label,
            "status": self.status,
            "tier": self.tier,
            "requires_confirm": self.requires_confirm,
            "note": self.note,
        }


@dataclass
class ActionPlan:
    heard: str
    language: str  # "en" | "ml"
    mode: str  # "execute" | "cancel" | "clarify" | "chat"
    steps: list[PlanStep] = field(default_factory=list)
    ack_text: str = ""
    clarify_question: str = ""
    confidence: float = 0.0
    source: str = "semantic"  # "semantic" | "llm_planner" | "chat"

    def to_dict(self) -> dict[str, Any]:
        return {
            "heard": self.heard,
            "language": self.language,
            "mode": self.mode,
            "steps": [s.to_dict() for s in self.steps],
            "ack_text": self.ack_text,
            "clarify_question": self.clarify_question,
            "confidence": round(self.confidence, 2),
            "source": self.source,
        }


# Single source of truth for LLM JSON planner fallback & validation
ACTION_CATALOG: dict[str, str] = {
    "creator_identity": "Tell the user who created/built ORYON (args: {})",
    "greeting": "Respond to a short greeting (args: {})",
    "lang_switch": "Switch reply language (args: {language: 'en'|'ml'|'auto'})",
    "system_time": "Report current local time (args: {})",
    "system_date": "Report today's date and weekday (args: {})",
    "system_battery": "Report battery percentage and charging state (args: {})",
    "system_gpu": "Report GPU/VRAM/CPU/RAM workload (args: {})",
    "system_status": "Report overall laptop health summary (args: {})",
    "screenshot": "Take a desktop screenshot (args: {})",
    "set_wallpaper": "Change Windows desktop wallpaper to an ORYON world scene or specified image path (args: {path: str})",
    "media_volume": "Adjust volume or mute (args: {action: 'volume_up'|'volume_down'|'mute', steps: 4})",
    "open_app": "Open any Windows/Store/web app (args: {app_name: str})",
    "close_app": "Close a running Windows app (args: {app_name: str})",
    "youtube_play": "Open YouTube or play first video/search (args: {query: str, play_first: bool})",
    "youtube_select_nth": "Select & click 1st/2nd/3rd/Nth or title-matched video visible on open YouTube tab/screen (args: {index: int, query: str})",
    "screen_describe": "Capture screen on-demand and describe visible content using local vision (args: {question: str})",
    "webmail_read": "Read open webmail inbox tab (Gmail/Outlook/Yahoo) via browser DOM or screen vision (args: {provider: str})",
    "wikipedia_search": "Open Wikipedia article for topic (args: {query: str})",
    "web_search": "Search the web for query (args: {query: str})",
    "send_email": "Draft/send email (requires recipient & body; Tier 2 confirm) (args: {recipient: str, subject: str, body: str})",
    "send_whatsapp": "Open WhatsApp or send message (requires confirm) (args: {recipient: str, message: str})",
    "world_go_space": "Board spaceship and travel to sky/space/planet (args: {planet: 'earth'|'moon'|'mars'|'saturn', auto_return: bool})",
    "world_exit_space": "Return from space/station back down to village/ground (args: {})",
    "world_space_station": "Enter orbital space station (args: {})",
    "world_observe_moon": "Observe the Moon using telescope in space station (args: {})",
    "world_climb_palm": "Climb the coconut tree (args: {})",
    "world_drop_coconuts": "Climb coconut tree and drop coconuts (args: {})",
    "world_pick_coconuts": "Pick up fallen coconuts and place in basket (args: {})",
    "world_dig": "Pick up axe/pickaxe and dig soil (args: {})",
    "world_plant": "Dig soil and plant a new tree (args: {})",
    "world_fish": "Walk to lake pier and go fishing (args: {})",
    "world_sit_chair": "Walk to chair and sit down (args: {})",
    "world_stand_up": "Stand up from chair (args: {})",
    "world_drive_car": "Start and drive the courtyard car (args: {})",
    "world_door": "Open or close the villa door (args: {open: bool})",
    "world_weather": "Set weather snow/rain/clear (args: {mode: 'snow'|'rain'|'clear'})",
    "world_time_of_day": "Set sky day/sunset/night/auto (args: {mode: 'day'|'sunset'|'night'|'auto'})",
    "world_goto": "Walk to location desk/pond/garden/center (args: {target: 'desk'|'pond'|'garden'|'center'})",
    "world_goto_place": "Travel to a named Earth or Space world place (Home, Puranadu, Camping, Meadow, Lion Plains, Highlands, Motel Road, Greenridge, Snow Peak, Last Tide, Port Rustiko, Cobalt City, Neon City, Enlanda, Orbit Station, Babbage Station, Up Base, Bridge Bay, Dark Chamber, Taris, Blue Moon, Black Hole) (args: {place: str, label: str})",
    "world_goto_object": "Walk to any 3D object, face it, and touch it (args: {target: str})",
    "unsupported_action": "Honestly refuse impossible action in this world (args: {requested: str})",
    "world_wave": "Wave hand at user (args: {})",
    "world_rl": "Toggle autonomous patrol mode (args: {enabled: bool})",
    "world_inside": "Show interior view of villa (args: {enabled: bool})",
    "world_stop_return": "Stop current 3D task, put tool back, stand at center (args: {})",
    "hud_scene": "Switch HUD view (args: {scene: 'world'|'earth'|'solar'|'core'|'math'|'neural'|'mail'|'telemetry'|'harness'|'alerts', target: str})",
    "dev_create_folder": "Create project folder (Phase 5 automation) (args: {name: str})",
    "dev_write_code": "Write code snippet in VS Code (Phase 5 automation) (args: {code: str, filename: str})",
    "dev_run_code": "Run active file in VS Code (Phase 5 automation) (args: {filename: str})",
    "os_file_transfer": "Copy/paste file in Explorer (Phase 5 automation) (args: {source: str, destination: str})",
    "os_store_install": "Install app via Store/winget (Phase 5 confirm) (args: {app_name: str})",
    "os_copilot_ask": "Ask Windows Copilot a question (Phase 5) (args: {question: str})",
    "os_vantage_scan": "Run Lenovo Vantage scan (Phase 5) (args: {})",
}


# Single-token ASR / non-native typo normalization (NO full-phrase hardcoding)
_TOKEN_TYPOS: dict[str, str] = {
    "youtbe": "youtube",
    "yutube": "youtube",
    "utube": "youtube",
    "youtub": "youtube",
    "yt": "youtube",
    "watsapp": "whatsapp",
    "whatsap": "whatsapp",
    "wattsapp": "whatsapp",
    "wassap": "whatsapp",
    "wtsp": "whatsapp",
    "gmal": "gmail",
    "gmial": "gmail",
    "e-mail": "email",
    "emai": "email",
    "batery": "battery",
    "battry": "battery",
    "bettery": "battery",
    "baterry": "battery",
    "bat": "battery",
    "screnshot": "screenshot",
    "screenshort": "screenshot",
    "screensht": "screenshot",
    "sshot": "screenshot",
    "cocnut": "coconut",
    "cocnuts": "coconut",
    "coconot": "coconut",
    "cocunut": "coconut",
    "conut": "coconut",
    "calculater": "calculator",
    "calc": "calculator",
    "calulator": "calculator",
    "notepd": "notepad",
    "notpad": "notepad",
    "vscod": "vscode",
    "vs-code": "vscode",
    "telscope": "telescope",
    "telescop": "telescope",
    "teleskope": "telescope",
    "roket": "rocket",
    "rockt": "rocket",
    "volum": "volume",
    "volumn": "volume",
    "vol": "volume",
    "soud": "sound",
    "clime": "climb",
    "clim": "climb",
    "clymb": "climb",
    "tme": "time",
    "tym": "time",
    "stasion": "station",
    "statn": "station",
    "fshing": "fishing",
    "opn": "open",
    "opan": "open",
    "oppen": "open",
    "clos": "close",
    "serch": "search",
    "sarch": "search",
    "seach": "search",
    "brwser": "browser",
    "explrer": "explorer",
    "wikpedia": "wikipedia",
    "wikipidia": "wikipedia",
    "wiki": "wikipedia",
    "copilet": "copilot",
    "copilote": "copilot",
    "vantge": "vantage",
    "dowload": "download",
    "downlod": "download",
    "instal": "install",
    "chrg": "charge",
    "charj": "charge",
    "charing": "charging",
    "spase": "space",
    "spac": "space",
    "chr": "chair",
    "chare": "chair",
    "trai": "tree",
    "trre": "tree",
    "plnt": "plant",
    "pls": "please",
    "plz": "please",
    "plss": "please",
    "u": "you",
    "ur": "your",
    "mornig": "morning",
    "evning": "evening",
    "nite": "night",
    "dwn": "down",
    "bk": "back",
    "eng": "english",
    "mal": "malayalam",
    "ml": "malayalam",
    "en": "english",
    "pickax": "pickaxe",
    "ax": "axe",
    "wndow": "window",
    "chrime": "chrome",
    "chrom": "chrome",
    "edg": "edge",
}

_FILLER_RE = re.compile(
    r"\b(?:hey\s+oryon|hi\s+oryon|hello\s+oryon|oryon|ok\s+oryon|please|kindly|can\s+you|could\s+you|"
    r"would\s+you|will\s+you|i\s+want\s+you\s+to|i\s+want\s+to|i\s+want|i\s+need\s+you\s+to|"
    r"i\s+need\s+to|i\s+would\s+like\s+to|let\s+us|lets|just|for\s+me|right\s+now|now\s+please|bro|buddy|friend)\b",
    re.IGNORECASE,
)

# Leading action verbs indicating a clause boundary on "and" / ","
_ACTION_STARTERS = {
    "open", "launch", "start", "run", "execute", "close", "quit", "exit", "play", "watch", "search",
    "find", "lookup", "google", "wikipedia", "ask", "tell", "check", "show", "display", "switch",
    "change", "set", "turn", "make", "put", "increase", "decrease", "raise", "lower", "mute", "unmute",
    "take", "capture", "grab", "pick", "collect", "gather", "drop", "shake", "knock", "climb", "dig",
    "chop", "plant", "grow", "fish", "catch", "sit", "stand", "drive", "move", "walk", "go", "fly",
    "travel", "board", "enter", "leave", "come", "return", "land", "ascend", "observe", "look", "view",
    "visit", "wave", "create", "write", "save", "copy", "paste", "delete", "remove", "download", "install",
    "send", "email", "mail", "message", "text", "speak", "talk", "reply", "stop", "cancel", "abort",
    "shut", "bring", "give", "what", "whats", "how",
}

_APP_MAP: list[tuple[tuple[str, ...], str, str]] = [
    (("antigravity", "anti gravity", "anti-gravity", "ആന്റി ഗ്രാവിറ്റി", "ആന്റിഗ്രാവിറ്റി"), "antigravity", "Antigravity"),
    (("vs code", "vscode", "visual studio code", "വി എസ് കോഡ്", "വിഎസ് കോഡ്"), "vscode", "VS Code"),
    (("calculator", "കാൽക്കുലേറ്റർ"), "calculator", "Calculator"),
    (("notepad", "നോട്ട്പാഡ്"), "notepad", "Notepad"),
    (("terminal", "powershell", "cmd", "command prompt", "ടെർമിനൽ"), "terminal", "Terminal"),
    (("file explorer", "explorer", "files", "my computer", "ഫയൽ എക്സ്പ്ലോറർ", "ഫയൽ മാനേജർ"), "explorer", "File Explorer"),
    (("windows settings", "settings", "control panel", "സെറ്റിംഗ്സ്"), "settings", "Settings"),
    (("lenovo vantage", "vantage"), "lenovo vantage", "Lenovo Vantage"),
    (("microsoft store", "ms store", "windows store"), "microsoft store", "Microsoft Store"),
    (("copilot", "ms copilot", "windows copilot"), "copilot", "Copilot"),
    (("chrome", "google chrome", "ക്രോം"), "chrome", "Chrome"),
    (("edge", "microsoft edge", "എഡ്ജ്"), "edge", "Edge"),
    (("gmail", "google mail", "email app", "mail app", "ജിമെയിൽ"), "gmail", "Gmail"),
    (("youtube", "യൂട്യൂബ്"), "youtube", "YouTube"),
    (("whatsapp", "വാട്സ്ആപ്പ്"), "whatsapp", "WhatsApp"),
    (("steam", "സ്റ്റീം"), "steam", "Steam"),
    (("paint", "mspaint"), "paint", "Paint"),
    (("browser", "web browser", "internet", "ബ്രൗസർ"), "edge", "Browser"),
    (("camera", "ക്യാമറ"), "camera", "Camera"),
    (("clock",), "clock", "Clock"),
    (("store",), "microsoft store", "Microsoft Store"),
]

_STOP_STANDALONE = {
    "stop", "cancel", "abort", "halt", "stop all", "stop now", "stop everything", "cancel all",
    "cancel that", "cancel it", "stop it", "stop that", "never mind", "nevermind", "forget it",
    "leave it", "quit that", "abort all", "no stop", "please stop", "please cancel",
    "നിർത്തൂ", "നിർത്തു", "റദ്ദാക്കൂ", "മതി", "കാൻസൽ", "സ്റ്റോപ്പ്", "നിർത്ത", "മതിയാക്കൂ", "വേണ്ട",
}

_PURE_CHAT_STARTERS = (
    "why ", "how does ", "how do ", "how is ", "explain ", "describe ", "define ", "tell me a ",
    "write a poem", "write a story", "what is the meaning", "who is ", "difference between",
    "compare ", "summarize ", "translate ", "is it true", "do you like", "can you think",
    "എന്താണ് ", "എങ്ങനെയാണ് ", "വിവരിക്ക", "പറഞ്ഞു തരൂ", "കഥ പറ", "കവിത",
)

_ACTION_HINT_WORDS = {
    "open", "launch", "start", "close", "quit", "play", "search", "find", "youtube", "wikipedia",
    "gmail", "email", "mail", "whatsapp", "message", "send", "volume", "sound", "mute", "loud",
    "quiet", "screenshot", "battery", "charge", "power", "time", "date", "gpu", "vram", "cpu",
    "ram", "memory", "workload", "status", "space", "sky", "orbit", "rocket", "spaceship", "planet",
    "mars", "saturn", "moon", "earth", "station", "telescope", "climb", "coconut", "palm", "tree",
    "pick", "drop", "dig", "axe", "pickaxe", "plant", "fish", "fishing", "lake", "pond", "chair",
    "sit", "stand", "car", "drive", "door", "snow", "rain", "weather", "night", "sunset", "day",
    "morning", "farm", "garden", "desk", "inside", "wave", "patrol", "stop", "cancel", "abort",
    "folder", "code", "python", "run", "copy", "paste", "delete", "install", "download", "store",
    "copilot", "vantage", "scan", "vscode", "english", "malayalam", "language", "created", "made",
    "built", "hi", "hello", "hey", "outside", "ground", "down", "village", "come", "return",
    "check", "tell", "grab", "show", "look", "watch", "get", "bring", "move", "turn", "take",
    "display", "picture", "photo", "laptop", "juice", "fruit", "star", "stars", "send",
    "തുറ", "എടു", "ഓപ്പൺ", "അടയ്", "പ്ലേ", "സേർച്ച്", "യൂട്യൂബ്", "വിക്കി", "ജിമെയിൽ", "മെയിൽ",
    "വാട്സ്", "ശബ്ദം", "സൗണ്ട്", "മ്യൂട്ട്", "സ്ക്രീൻഷോട്ട്", "ബാറ്ററി", "ചാർജ്", "സമയം", "തീയതി",
    "ജിപിയു", "റാം", "സ്പേസ്", "ആകാശ", "റോക്കറ്റ്", "ചൊവ്വ", "ശനി", "ചന്ദ്ര", "ഭൂമി", "നിലയ",
    "ടെലിസ്കോപ്പ", "തെങ്ങ", "തേങ്ങ", "മരം", "കയറ", "മഴു", "കിള", "നട", "ചെടി", "മീൻ", "ചൂണ്ട",
    "തടാക", "കുള", "കസേര", "ഇരിക്ക", "എഴുന്നേൽ", "കാർ", "വണ്ടി", "വാതിൽ", "മഞ്ഞ്", "സ്നോ", "മഴ",
    "രാത്രി", "പകൽ", "കൃഷി", "പൂന്തോട്ട", "നിർത്ത", "റദ്ദാക്ക", "മതി", "പുറത്ത", "തിരിച്ച",
    "ഇംഗ്ലീഷ്", "മലയാളം", "ഉണ്ടാക്കി", "ഹലോ", "നമസ്കാരം",
}


def has_malayalam(text: str) -> bool:
    return any(0x0D00 <= ord(ch) <= 0x0D7F for ch in text)


def normalize_for_intent(text: str) -> str:
    """Normalize Unicode, fix single-word ASR/typos, and collapse multi-word names."""
    s = nfc(text or "").strip().lower()
    # Normalize curly quotes & stray punctuation spacing (keep commas/semicolons for splitting separately)
    s = s.replace("\u2019", "'").replace("\u2018", "'")
    s = s.replace("vs code", "vscode").replace("visual studio code", "vscode")
    s = s.replace("what is", "whats").replace("what's", "whats").replace("who's", "whos")
    s = s.replace("don't", "dont").replace("can't", "cant").replace("i'm", "im")
    # Token-level typo repair while preserving punctuation delimiters
    parts = re.split(r"(\s+|[,;:.!?()]+)", s)
    fixed: list[str] = []
    for p in parts:
        fixed.append(_TOKEN_TYPOS.get(p, p))
    out = "".join(fixed)
    return re.sub(r"\s+", " ", out).strip()


def _strip_fillers(s: str) -> str:
    cleaned = _FILLER_RE.sub(" ", s)
    return re.sub(r"\s+", " ", cleaned).strip(" .,!?;:")


def split_clauses(raw_text: str) -> list[str]:
    """Split multi-step commands into ordered clauses while handling inline self-correction."""
    s = nfc(raw_text or "").strip()
    if not s:
        return []

    # Handle inline self-correction: "open notepad, wait no, open calculator"
    corr = re.split(r"\b(?:wait\s+no|no\s+wait|actually\s+no|sorry\s+i\s+mean|i\s+mean)\b[, ]*", s, flags=re.IGNORECASE)
    if len(corr) > 1 and corr[-1].strip():
        s = corr[-1].strip()

    # Do not shatter literal code blocks or quoted strings containing "and"/","
    if "print(" in s.lower() or "def " in s.lower() or "for " in s.lower() and ":" in s:
        # Still split leading "open vs code, write ..." and trailing "and run it"
        parts_code: list[str] = []
        m_head = re.match(r"^(open\s+(?:vs\s*code|vscode)[^,;]*)[,;]\s*(?:and\s+|then\s+)?(.+)$", s, re.IGNORECASE)
        if m_head:
            parts_code.append(m_head.group(1).strip())
            s = m_head.group(2).strip()
        m_tail = re.match(r"^(.+?)(?:,\s*|\s+)(?:and\s+)?(?:then\s+)?(run\s+it|run\s+that|run\s+the\s+(?:file|code|script)|execute\s+it)\s*\.?$", s, re.IGNORECASE)
        if m_tail:
            parts_code.append(m_tail.group(1).strip())
            parts_code.append(m_tail.group(2).strip())
            return [c for c in parts_code if c]
        if parts_code:
            parts_code.append(s)
            return [c for c in parts_code if c]

    # First split on unambiguous sequential markers
    chunks = re.split(
        r"\s*(?:;|(?:\band\s+then\b)|(?:\bafter\s+that\b)|(?:\bthen\b)|പിന്നെ|അതിനുശേഷം|എന്നിട്ട്)\s*",
        s,
        flags=re.IGNORECASE,
    )
    out: list[str] = []
    for ch in chunks:
        ch = ch.strip(" ,.")
        if not ch:
            continue
        # Carefully split on ", and " / "," / " and " ONLY if RHS starts with an action verb (or clear ML action)
        sub_parts = re.split(r"\s*(?:,\s*and\s+|,\s+|\s+and\s+)\s*", ch, flags=re.IGNORECASE)
        if len(sub_parts) == 1:
            out.append(ch)
            continue
        acc = sub_parts[0].strip()
        for nxt in sub_parts[1:]:
            nxt_s = nxt.strip()
            if not nxt_s:
                continue
            nxt_norm = _strip_fillers(normalize_for_intent(nxt_s))
            first_word = nxt_norm.split(" ", 1)[0] if nxt_norm else ""
            prev_norm = normalize_for_intent(acc)
            # Keep "send email to X and say Y" / "open youtube and play X" cohesive where RHS is a direct continuation
            keep_joined = (
                first_word in ("say", "saying", "tell") and any(w in prev_norm for w in ("email", "mail", "message", "whatsapp"))
            ) or (
                first_word == "back" and any(w in prev_norm for w in ("go", "fly", "travel", "space", "mars", "saturn", "moon", "come"))
            )
            if not keep_joined and (
                first_word in _ACTION_STARTERS
                or any(k in nxt_s for k in ("തുറ", "അടയ്", "കയറ", "പറിക്ക", "നട", "കിള", "എടു", "പ്ലേ", "കൂട്ട", "കുറ", "നിർത്ത", "തിരിച്ച", "വയ്ക്ക"))
            ):
                if acc:
                    out.append(acc)
                acc = nxt_s
            else:
                acc = f"{acc} and {nxt_s}"
        if acc:
            out.append(acc)
    return out


def _detect_app(norm_clause: str) -> tuple[str, str] | None:
    for keys, app_key, label in _APP_MAP:
        for k in keys:
            if k in norm_clause:
                return app_key, label
    return None


def _tokens(norm_s: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9\u0d00-\u0d7f_]+", norm_s) if t}


def _strip_leading_verb_noise(raw: str, remove_words: tuple[str, ...]) -> str:
    s = raw.strip(" .,!?")
    for w in remove_words:
        s = re.sub(rf"\b{re.escape(w)}\b", " ", s, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", s).strip(" .,!?\"'")


def _step_label(action: str, args: dict[str, Any], lang: str) -> str:
    if lang == "ml":
        labels_ml = {
            "creator_identity": "സ്രഷ്ടാവിനെ കുറിച്ച് പറയുക",
            "greeting": "അഭിവാദ്യം ചെയ്യുക",
            "lang_switch": f"ഭാഷ {args.get('language', 'auto')} ആക്കുക",
            "system_time": "സമയം പറയുക",
            "system_date": "തീയതി പറയുക",
            "system_battery": "ബാറ്ററി നില പരിശോധിക്കുക",
            "system_gpu": "ജിപിയു/സിപിയു നില പരിശോധിക്കുക",
            "system_status": "സിസ്റ്റം സ്റ്റാറ്റസ് പറയുക",
            "screenshot": "സ്ക്രീൻഷോട്ട് എടുക്കുക",
            "set_wallpaper": "വാൾപേപ്പർ മാറ്റുക",
            "media_volume": "ശബ്ദം മാറ്റുക",
            "open_app": f"{args.get('label') or args.get('app_name', 'ആപ്പ്')} തുറക്കുക",
            "close_app": f"{args.get('app_name', 'ആപ്പ്')} അടയ്ക്കുക",
            "youtube_play": f"യൂട്യൂബ്: {args.get('query') or 'ആദ്യ വീഡിയോ'}",
            "youtube_select_nth": f"സ്ക്രീനിലെ #{args.get('index', 1)} വീഡിയോ",
            "screen_describe": "സ്ക്രീൻ പരിശോധിക്കുക",
            "webmail_read": f"വെബ് മെയിൽ വായിക്കുക ({args.get('provider', 'auto')})",
            "wikipedia_search": f"വിക്കിപീഡിയ: {args.get('query', '')}",
            "web_search": f"വെബ് സേർച്ച്: {args.get('query', '')}",
            "send_email": f"മെയിൽ അയയ്ക്കുക ({args.get('recipient', '?')})",
            "send_whatsapp": f"വാട്സ്ആപ്പ് സന്ദേശം ({args.get('recipient', '?')})",
            "world_go_space": f"സ്പേസിലേക്ക് യാത്ര ({args.get('planet', 'earth')})",
            "world_exit_space": "ഭൂമിയിലേക്ക് തിരിച്ച് ഇറങ്ങുക",
            "world_space_station": "സ്പേസ് സ്റ്റേഷനിൽ കയറുക",
            "world_observe_moon": "ടെലിസ്കോപ്പിലൂടെ ചന്ദ്രനെ കാണുക",
            "world_climb_palm": "തെങ്ങിൽ കയറുക",
            "world_drop_coconuts": "തെങ്ങിൽ കയറി തേങ്ങ ഇടുക",
            "world_pick_coconuts": "തേങ്ങ പെറുക്കി കൊട്ടയിൽ വയ്ക്കുക",
            "world_dig": "മഴു എടുത്ത് കിളയ്ക്കുക",
            "world_plant": "മരം നടുക",
            "world_fish": "മീൻ പിടിക്കാൻ പോകുക",
            "world_sit_chair": "കസേരയിൽ ഇരിക്കുക",
            "world_stand_up": "എഴുന്നേറ്റ് നിൽക്കുക",
            "world_drive_car": "കാർ ഓടിക്കുക",
            "world_door": "വാതിൽ തുറക്കുക" if args.get("open", True) else "വാതിൽ അടയ്ക്കുക",
            "world_weather": f"കാലാവസ്ഥ: {args.get('mode', 'snow')}",
            "world_time_of_day": f"ആകാശം: {args.get('mode', 'day')}",
            "world_goto": f"{args.get('target', 'center')}-ലേക്ക് നടക്കുക",
            "world_goto_place": f"{args.get('label') or args.get('place', 'place')}-ലേക്ക് യാത്ര",
            "world_goto_object": f"{args.get('target', 'object')}-അടുത്തേക്ക് നടന്ന് തൊടുക",
            "unsupported_action": "ഇത് ഇപ്പോൾ സാധ്യമല്ല",
            "world_wave": "കൈ വീശുക",
            "world_rl": "പട്രോൾ മോഡ് മാറ്റുക",
            "world_inside": "അകത്തേക്ക് നോക്കുക",
            "world_stop_return": "ആയുധം തിരിച്ചു വെച്ച് നിൽക്കുക",
            "hud_scene": f"HUD: {args.get('scene', 'world')}",
            "dev_create_folder": f"ഫോൾഡർ നിർമ്മിക്കുക: {args.get('name', 'project')}",
            "dev_write_code": "വി എസ് കോഡിൽ കോഡ് എഴുതുക",
            "dev_run_code": "കോഡ് റൺ ചെയ്യുക",
            "os_file_transfer": "ഫയൽ കോപ്പി/പേസ്റ്റ്",
            "os_store_install": f"{args.get('app_name', 'ആപ്പ്')} ഇൻസ്റ്റാൾ",
            "os_copilot_ask": "കോപൈലറ്റിനോട് ചോദിക്കുക",
            "os_vantage_scan": "ലെനോവോ വാന്റേജ് സ്കാൻ",
        }
        return labels_ml.get(action, action)
    labels_en = {
        "creator_identity": "Reply with creator name",
        "greeting": "Greet Ahmad",
        "lang_switch": f"Switch language to {args.get('language', 'auto')}",
        "system_time": "Read current time",
        "system_date": "Read today's date",
        "system_battery": "Check battery level",
        "system_gpu": "Check GPU/CPU/RAM workload",
        "system_status": "Report system status",
        "screenshot": "Take a screenshot",
        "set_wallpaper": "Change desktop wallpaper",
        "media_volume": f"Audio: {str(args.get('action', 'volume')).replace('_', ' ')}",
        "open_app": f"Open {args.get('label') or args.get('app_name', 'app')}",
        "close_app": f"Close {args.get('app_name', 'app')}",
        "youtube_play": f"Play on YouTube: {args.get('query') or 'first video'}" if args.get("play_first") else "Open YouTube",
        "youtube_select_nth": f"Click video #{args.get('index', 1)} on screen",
        "screen_describe": "Inspect current screen",
        "webmail_read": f"Read open {args.get('provider', 'webmail')} tab",
        "wikipedia_search": f"Open Wikipedia: {args.get('query', '')}",
        "web_search": f"Search web: {args.get('query', '')}",
        "send_email": f"Email {args.get('recipient', '?')} (confirm first)",
        "send_whatsapp": f"WhatsApp {args.get('recipient', '?')} (confirm first)",
        "world_go_space": f"Fly spaceship to {args.get('planet', 'space')}",
        "world_exit_space": "Return down to village",
        "world_space_station": "Enter orbital space station",
        "world_observe_moon": "Observe Moon via telescope",
        "world_climb_palm": "Climb coconut palm",
        "world_drop_coconuts": "Climb palm & drop coconuts",
        "world_pick_coconuts": "Pick up coconuts to basket",
        "world_dig": "Pick up pickaxe & dig",
        "world_plant": "Plant a new tree",
        "world_fish": "Go fishing at lake",
        "world_sit_chair": "Sit on chair",
        "world_stand_up": "Stand up",
        "world_drive_car": "Drive courtyard car",
        "world_door": "Open villa door" if args.get("open", True) else "Close villa door",
        "world_weather": f"Set weather: {args.get('mode', 'snow')}",
        "world_time_of_day": f"Set sky: {args.get('mode', 'day')}",
        "world_goto": f"Walk to {args.get('target', 'center')}",
        "world_goto_place": f"Travel to {args.get('label') or args.get('place', 'place')}",
        "world_goto_object": f"Walk to & touch {args.get('target', 'object')}",
        "unsupported_action": "Cannot perform in this world",
        "world_wave": "Wave hand",
        "world_rl": "Start auto patrol" if args.get("enabled") else "Stop auto patrol",
        "world_inside": "Show villa interior",
        "world_stop_return": "Put tool away & return",
        "hud_scene": f"Show {args.get('scene', 'world')} view",
        "dev_create_folder": f"Create folder '{args.get('name', 'new_project')}'",
        "dev_write_code": f"Write code to {args.get('filename', 'script.py')}",
        "dev_run_code": f"Run {args.get('filename', 'code')} in VS Code",
        "os_file_transfer": "Copy & paste file in Explorer",
        "os_store_install": f"Install {args.get('app_name', 'app')} (confirm first)",
        "os_copilot_ask": f"Ask Copilot: {str(args.get('question', ''))[:40]}",
        "os_vantage_scan": "Run Lenovo Vantage scan",
    }
    return labels_en.get(action, action)


def _mk(step_id: int, action: str, args: dict[str, Any], lang: str, tier: int = 0, note: str = "") -> PlanStep:
    return PlanStep(
        id=step_id,
        action=action,
        args=args,
        label=_step_label(action, args, lang),
        tier=tier,
        requires_confirm=(tier == 2),
        note=note,
    )


def _classify_clause(
    raw_clause: str,
    full_norm: str,
    lang: str,
    step_id: int,
    prev_actions: set[str],
) -> tuple[str, PlanStep | None, str, float]:
    """Return (kind, step_or_none, clarify_q, confidence). kind: 'step'|'cancel'|'clarify'|'none'."""
    norm_full = normalize_for_intent(raw_clause)
    norm = _strip_fillers(norm_full)
    toks = _tokens(norm)
    if not norm:
        return "none", None, "", 0.0

    # 0. Standalone universal cancel/stop
    if norm in _STOP_STANDALONE or (
        toks <= {"stop", "cancel", "abort", "halt", "all", "everything", "now", "it", "that", "action", "നിർത്തൂ", "നിർത്തു", "റദ്ദാക്കൂ", "മതി", "കാൻസൽ", "വേണ്ട"}
        and bool(toks & {"stop", "cancel", "abort", "halt", "നിർത്തൂ", "നിർത്തു", "റദ്ദാക്കൂ", "മതി", "കാൻസൽ"})
    ):
        return "cancel", None, "", 1.0

    # Pure explanatory / creative questions go straight to chat LLM (except creator / time / date / battery / gpu)
    is_creator = (
        bool(toks & {"who", "whos", "ആരാ", "ആരാണ്", "ആര്", "aara"})
        and bool(toks & {"made", "created", "built", "developed", "creator", "maker", "owner", "undakkiyath", "നിർമ്മിച്ചത്", "ഉണ്ടാക്കിയത്"})
    ) or any(k in norm for k in ("who made you", "who created you", "നിന്നെ ഉണ്ടാക്കിയത്", "ആരാ നിന്നെ ഉണ്ടാക്കിയത്", "undakkiyath aara"))
    if is_creator:
        return "step", _mk(step_id, "creator_identity", {}, lang), "", 0.99

    if norm.startswith(_PURE_CHAT_STARTERS) and not any(k in toks for k in ("time", "date", "battery", "charge", "gpu", "cpu", "ram", "workload", "status")):
        return "none", None, "", 0.0

    # 1. Language switch
    if any(k in norm for k in ("speak english", "english only", "english mode", "switch to english", "talk in english", "reply in english", "ഇംഗ്ലീഷിൽ സംസാരി", "ഇംഗ്ലീഷ് മോഡ്")) or (
        "english" in toks and bool(toks & {"speak", "talk", "reply", "switch", "language", "only", "mode"})
    ):
        return "step", _mk(step_id, "lang_switch", {"language": "en"}, lang), "", 0.96
    if any(k in norm for k in ("speak malayalam", "malayalam only", "malayalam mode", "switch to malayalam", "talk in malayalam", "reply in malayalam", "മലയാളത്തിൽ സംസാരി", "മലയാളം മോഡ്")) or (
        "malayalam" in toks and bool(toks & {"speak", "talk", "reply", "switch", "language", "only", "mode"})
    ):
        return "step", _mk(step_id, "lang_switch", {"language": "ml"}, lang), "", 0.96
    if any(k in norm for k in ("auto language", "both languages", "bilingual", "ഓട്ടോ ലാംഗ്വേജ്")):
        return "step", _mk(step_id, "lang_switch", {"language": "auto"}, lang), "", 0.95

    # 1B. Honest refusal for clearly unsupported physical/impossible actions (Rule 5 & Phase 4)
    if any(k in norm for k in ("swim underwater", "dive underwater", "cook biryani", "cook food", "bake a cake", "teleport to another galaxy", "build a skyscraper", "fly to another galaxy", "time travel")):
        return "step", _mk(step_id, "unsupported_action", {"requested": raw_clause.strip()}, lang, tier=0), "", 0.94

    # 2. Short greeting
    greet_toks = {"hi", "hello", "hey", "yo", "namaskaram", "ഹലോ", "നമസ്കാരം", "ഹായ്"}
    if norm in greet_toks or (len(toks) <= 3 and bool(toks & greet_toks) and any(k in norm for k in ("good morning", "good afternoon", "good evening", "morning", "evening")) or (len(toks) <= 2 and bool(toks & greet_toks))):
        return "step", _mk(step_id, "greeting", {}, lang), "", 0.96

    # 2A. On-demand screen inspection & webmail tab reading
    if (
        any(k in norm for k in ("what is on my screen", "whats on my screen", "what's on my screen", "describe my screen", "read my screen", "look at my screen", "see my screen", "inspect screen", "സ്ക്രീനിൽ എന്താ", "സ്ക്രീൻ നോക്ക", "സ്ക്രീൻ വായിക്ക"))
        or ("screen" in toks and bool(toks & {"read", "describe", "look", "check", "see", "explain", "whats", "what"}))
    ):
        return "step", _mk(step_id, "screen_describe", {"question": raw_clause.strip()}, lang, tier=0), "", 0.95

    if any(k in norm for k in ("read webmail", "read my webmail", "check webmail", "open webmail", "read my outlook", "check outlook mail", "check yahoo mail", "read open gmail", "gmail tab", "വെബ് മെയിൽ", "വെബ്മെയിൽ")):
        prov = "outlook" if "outlook" in norm else ("yahoo" if "yahoo" in norm else ("gmail" if "gmail" in norm else "auto"))
        return "step", _mk(step_id, "webmail_read", {"provider": prov}, lang, tier=1), "", 0.94

    # 2B. Ordinal video selection on visible YouTube screen (2nd/3rd/4th/5th, or explicit "on screen")
    _ord_map = {
        "second": 2, "2nd": 2, "two": 2, "രണ്ടാമത്തെ": 2, "രണ്ടാം": 2,
        "third": 3, "3rd": 3, "three": 3, "മൂന്നാമത്തെ": 3, "മൂന്നാം": 3,
        "fourth": 4, "4th": 4, "four": 4, "നാലാമത്തെ": 4, "നാലാം": 4,
        "fifth": 5, "5th": 5, "five": 5, "അഞ്ചാമത്തെ": 5, "അഞ്ചാം": 5,
    }
    has_video_word = bool(toks & {"video", "vid", "clip", "song", "youtube"}) or any(k in norm for k in ("വീഡിയോ", "പാട്ട്", "യൂട്യൂബ"))
    has_screen_ctx = any(k in norm for k in ("on screen", "this screen", "this window", "current window", "സ്ക്രീനിലെ", "സ്ക്രീനിൽ", "ഇവിടെ കാണുന്ന"))
    ord_hit = next((num for w, num in _ord_map.items() if w in toks or w in norm), None)
    if has_video_word and ord_hit is not None:
        return "step", _mk(step_id, "youtube_select_nth", {"index": ord_hit, "query": ""}, lang, tier=1), "", 0.95
    if has_video_word and has_screen_ctx:
        if bool(toks & {"first", "1st", "one"}) or any(k in norm for k in ("ആദ്യത്തെ", "ഫസ്റ്റ്")):
            return "step", _mk(step_id, "youtube_select_nth", {"index": 1, "query": ""}, lang, tier=1), "", 0.95
        tq = re.sub(
            r"\b(?:play|click|open|watch|select|choose|that|the|this|on|in|from|screen|window|current|visible|video|vid|clip|youtube|please)\b",
            " ",
            raw_clause,
            flags=re.IGNORECASE,
        )
        tq = re.sub(
            r"(സ്ക്രീനിലെ|സ്ക്രീനിൽ|ഇവിടെ|കാണുന്ന|വീഡിയോ|ഒന്ന്|പ്ലേ|ചെയ്യൂ|ചെയ്യ്|എടുക്കൂ|തുറക്കൂ|ക്ലിക്ക്)",
            " ",
            tq,
        )
        tq = re.sub(r"\s+", " ", tq).strip(" .,!?")
        if tq:
            return "step", _mk(step_id, "youtube_select_nth", {"index": 1, "query": tq}, lang, tier=1), "", 0.95

    # 2C. Check explicit online media/reference targets FIRST so "wikipedia article about mars" never launches a rocket!
    yt_hit = bool(toks & {"youtube", "trailer"}) or any(
        k in norm for k in ("യൂട്യൂബ", "യുട്യൂബ്", "ട്രെയിലർ", "first video", "ഫസ്റ്റ് വീഡിയോ", "ആദ്യത്തെ വീഡിയോ")
    )
    if yt_hit:
        play_verbs = {"play", "watch", "search", "find", "put", "song", "video", "trailer", "movie", "music", "first", "track"}
        wants_play = bool(toks & play_verbs) or any(k in norm for k in ("പ്ലേ", "പാട്ട്", "ട്രെയിലർ", "വീഡിയോ", "മൂവി", "കാണിക്കൂ"))
        wants_first = any(k in norm for k in ("first video", "first on youtube", "ഫസ്റ്റ് വീഡിയോ", "ആദ്യത്തെ വീഡിയോ", "കിടക്കുന്ന വീഡിയോ"))
        if wants_play:
            q_clean = re.sub(
                r"\b(?:youtube|yt|utube|yutube|open|launch|play|watch|search|find|put|first|video|result|for|on|in|the|a|me|please|can|you|could|full|original)\b",
                " ",
                raw_clause,
                flags=re.IGNORECASE,
            )
            q_clean = re.sub(
                r"(യൂട്യൂബിലെ|യൂട്യൂബിൽ|യൂട്യൂബ്|യൂട്യൂബ|യുട്യൂബ്|ഒന്ന്|പ്ലേ|ചെയ്യൂ|ചെയ്യ്|ചെയ്യാൻ|എടുക്കൂ|തുറക്കൂ|കാണിക്കൂ|വേണം)",
                " ",
                q_clean,
            )
            q_clean = re.sub(r"\s+", " ", q_clean).strip(" .,!?")
            if not q_clean and ("trailer" in norm or "ട്രെയിലർ" in norm):
                q_clean = "latest movie trailer"
            if wants_first and not q_clean:
                return "step", _mk(step_id, "youtube_play", {"query": "", "play_first": True}, lang, tier=1), "", 0.95
            if q_clean:
                return "step", _mk(step_id, "youtube_play", {"query": q_clean, "play_first": True}, lang, tier=1), "", 0.95
        return "step", _mk(step_id, "open_app", {"app_name": "youtube", "label": "YouTube"}, lang, tier=1), "", 0.94

    # 2D. Named World Places (Earth & Space from WORLD_PLAN.md — checked BEFORE world_weather so "Snow Peak" never toggles snow!)
    _named_places: list[tuple[tuple[str, ...], str, str]] = [
        (("puranadu", "open house", "പുറനാട്", "പുറനാട്ട", "ഓപ്പൺ ഹൗസ്"), "puranadu", "Puranadu"),
        (("camping", "camp site", "campsite", "ക്യാമ്പിംഗ്", "ക്യാമ്പ്"), "camping", "Camping"),
        (("snow peak", "snow mountain", "സ്നോ പീക്ക്"), "snow_peak", "Snow Peak"),
        (("greenridge", "green ridge"), "greenridge", "Greenridge"),
        (("lion plains", "savannah"), "lion_plains", "Lion Plains"),
        (("motel road", "motel"), "motel_road", "Motel Road"),
        (("last tide",), "last_tide", "Last Tide"),
        (("port rustiko", "puerto rustiko", "rustiko"), "port_rustiko", "Port Rustiko"),
        (("cobalt city", "cobalt"), "cobalt_city", "Cobalt City"),
        (("neon city", "scifi city", "sci fi city"), "neon_city", "Neon City"),
        (("highlands", "highland"), "highlands", "Highlands"),
        (("meadow",), "meadow", "Meadow"),
        (("enlanda", "എൻലാൻഡ"), "enlanda", "Enlanda"),
        (("orbit station",), "orbit_station", "Orbit Station"),
        (("babbage station", "babbage"), "babbage_station", "Babbage Station"),
        (("up base",), "up_base", "Up Base"),
        (("bridge bay",), "bridge_bay", "Bridge Bay"),
        (("dark chamber", "dead space chamber"), "dark_chamber", "Dark Chamber"),
        (("blue moon",), "blue_moon", "Blue Moon"),
        (("black hole", "ബ്ലാക്ക് ഹോൾ"), "black_hole", "Black Hole"),
        (("taris",), "taris", "Taris"),
        (("go home", "go to home", "travel to home", "back to home", "return to home", "head home", "home cottage", "ഹോമിലേക്ക്"), "home", "Home"),
    ]
    for keys, pid, plabel in _named_places:
        if any(k in norm for k in keys):
            has_nav = pid == "home" or bool(toks & {"go", "travel", "drive", "fly", "visit", "take", "head", "open", "enter", "show", "reach", "move", "walk", "bring"}) or any(
                k in norm for k in ("പോക", "പോ", "വരൂ", "യാത്ര", "തുറ", "എടു")
            ) or len(toks) <= 3
            if has_nav:
                return "step", _mk(step_id, "world_goto_place", {"place": pid, "label": plabel}, lang, tier=1), "", 0.94

    if "wikipedia" in toks or "വിക്കിപീഡിയ" in norm:
        q = _strip_leading_verb_noise(raw_clause, ("search", "open", "find", "look", "up", "read", "show", "on", "in", "about", "for", "wikipedia", "wiki", "article", "page", "the", "please"))
        q = re.sub(r"(വിക്കിപീഡിയയിൽ|വിക്കിപീഡിയ|തിരയൂ|തിരയ്|കാണിക്കൂ|സേർച്ച്|സെർച്ച്|ചെയ്യൂ|ചെയ്യ്|ചെയ്യാൻ|ഒന്ന്|എടുക്കൂ)", " ", q)
        q = re.sub(r"\s+", " ", q).strip(" .,!?")
        if not q:
            return "clarify", None, ("വിക്കിപീഡിയയിൽ എന്താണ് തിരയേണ്ടത്?" if lang == "ml" else "Which topic should I open on Wikipedia?"), 0.88
        return "step", _mk(step_id, "wikipedia_search", {"query": q}, lang, tier=1), "", 0.94

    # 3. Exit space / come down / return to village / go outside
    # NOTE: Require genuine vertical/orbital return semantics so "sit down", "dig ground", "knock down coconuts" NEVER collide!
    has_non_exit_verb = bool(toks & {"sit", "dig", "digging", "plant", "coconut", "coconuts", "knock", "shake", "throw", "drop", "pluck", "pick", "grab", "volume", "sound", "audio"})
    has_orbit_return_word = bool(toks & {"exit", "leave", "land", "return", "outside", "village"}) or any(
        k in norm for k in ("പുറത്തിറങ്ങ", "പുറത്ത് ഇറങ്ങ", "പുറത്തേക്ക്", "പുറത്തുപോ", "സ്പേസിൽ നിന്ന്", "സ്റ്റേഷനിൽ നിന്ന്", "ഭൂമിയിലേക്ക് തിരി", "ഭൂമിയിൽ തിരി", "താഴേക്ക് വാ", "മഞ്ഞു ഗ്രാമം", "ഇറങ്ങൂ", "ഇറങ്ങ്")
    )
    has_orbit_noun = bool(toks & {"space", "station", "sky", "rocket", "spaceship", "orbit", "earth", "village"}) or any(
        k in norm for k in ("സ്പേസ", "സ്റ്റേഷ", "ഭൂമി", "പുറ", "താഴേ", "ഇറങ്ങ")
    )
    explicit_down = (
        not has_non_exit_verb
        and any(
            k in norm
            for k in (
                "come down", "go down", "get down", "bring down", "back down", "back to ground",
                "come back from space", "return from space", "return to earth", "back to earth",
                "exit space", "leave space", "leave station", "exit station",
                "go outside", "step outside", "come outside", "come out",
                "back to village", "return to village", "snow village", "land the rocket", "land rocket", "land now",
                "താഴേക്ക് വാ", "പുറത്തിറങ്ങ", "ഭൂമിയിലേക്ക് തിരി", "ഭൂമിയിൽ തിരി", "ഇറങ്ങൂ", "ഇറങ്ങ്", "സ്പേസിൽ നിന്ന്",
            )
        )
    ) or (
        norm in ("outside", "exit", "come down", "land", "go outside")
    ) or (
        not has_non_exit_verb and has_orbit_return_word and has_orbit_noun
        and not ("earth" in toks and not bool(toks & {"back", "return", "down", "land", "from", "leave", "exit", "outside", "ground", "village"}))
    )
    if explicit_down:
        if "world_climb_palm" in prev_actions and bool(toks & {"down", "back"}) and not bool(toks & {"space", "station", "earth", "village", "ground"}):
            return "step", _mk(step_id, "world_stop_return", {}, lang, tier=1), "", 0.88
        return "step", _mk(step_id, "world_exit_space", {}, lang, tier=1), "", 0.94

    # 4. Stop current task / put tool back (explicit task stop, NOT bare "stop")
    stop_task_hit = any(
        k in norm
        for k in (
            "put axe back", "put the axe back", "put away axe", "put tool back", "put away tool",
            "put down axe", "put down the axe", "drop axe", "drop the axe", "drop tool", "return axe",
            "stop digging", "stop climbing", "stop fishing", "stop working", "stop planting",
            "come back and stand", "stand still", "stand here", "return to center", "reset position",
            "തിരിച്ചു വെക്ക", "തിരിച്ചു വയ്ക്ക", "തിരിച്ച് വെക്ക", "തിരിച്ച് വയ്ക്ക",
            "താഴെ വെക്ക", "താഴെ വയ്ക്ക", "മഴു വെക്ക", "മഴു വയ്ക്ക", "മഴു മാറ്റ", "മഴു തിരിച്ചു", "മഴു താഴെ",
            "തിരിച്ചു വന്ന്", "തിരിച്ച് വന്ന്", "വന്ന് നിൽ", "വന്നു നിൽ", "നിൽക്കൂ", "നിൽക്ക്",
        )
    ) or (
        bool(toks & {"axe", "pickaxe", "tool", "മഴു"})
        and bool(toks & {"back", "away", "drop", "down", "return", "keep", "put", "stop", "തിരിച്ചു", "തിരിച്ച്", "താഴെ", "മാറ്റ"})
    ) or (
        "stop" in toks and bool(toks & {"digging", "dig", "climbing", "climb", "fishing", "fish", "working", "planting", "driving"})
    )
    if stop_task_hit:
        return "step", _mk(step_id, "world_stop_return", {}, lang, tier=1), "", 0.94

    # 5. Observe Moon / Telescope (use substring stems for agglutinative Malayalam!)
    if (
        "telescope" in toks
        or "ടെലിസ്കോ" in norm
        or (
            (bool(toks & {"moon", "lunar"}) or "ചന്ദ്ര" in norm)
            and (
                bool(toks & {"observe", "look", "view", "watch", "see", "inspect", "using", "with", "check", "telescope"})
                or any(k in norm for k in ("കാണ", "നോക്ക", "നിരീക്ഷ"))
            )
        )
    ):
        return "step", _mk(step_id, "world_observe_moon", {}, lang, tier=1), "", 0.95

    # 6. Orbital Space Station
    if any(k in norm for k in ("space station", "orbital station", "സ്പേസ് സ്റ്റേഷ", "ബഹിരാകാശ നിലയ")) or (
        "station" in toks and bool(toks & {"space", "orbit", "orbital", "go", "enter", "visit", "stay", "inside"})
    ):
        return "step", _mk(step_id, "world_space_station", {}, lang, tier=1), "", 0.95

    # 7. Coconut pick / drop / climb (concept-level so word order doesn't matter!)
    has_coco = bool(toks & {"coconut", "coconuts", "coco", "തേങ്ങ", "തേങ്ങകൾ"}) or "തേങ്ങ" in norm
    has_palm = bool(toks & {"tree", "trees", "palm", "palms", "coconut", "coconuts", "തെങ്ങ്", "തെങ്ങിൽ", "തെങ്ങി", "മരം", "മരത്തിൽ"}) or "തെങ്ങ" in norm or "മര" in norm
    if has_coco and (bool(toks & {"pick", "collect", "gather", "grab", "take", "harvest", "basket", "put", "fetch", "get"}) or any(k in norm for k in ("പറിക്ക", "പെറുക്ക", "എടു", "കൂട്ട", "കൊട്ടയിൽ", "വയ്ക്ക", "വെക്ക"))):
        if bool(toks & {"drop", "shake", "knock", "throw", "fall"}) or any(k in norm for k in ("ഇട", "വീഴ്ത്ത")):
            return "step", _mk(step_id, "world_drop_coconuts", {}, lang, tier=1), "", 0.95
        return "step", _mk(step_id, "world_pick_coconuts", {}, lang, tier=1), "", 0.93
    if has_coco and (bool(toks & {"drop", "shake", "knock", "pluck", "throw", "fall"}) or any(k in norm for k in ("ഇട", "വീഴ്ത്ത"))):
        return "step", _mk(step_id, "world_drop_coconuts", {}, lang, tier=1), "", 0.94
    if has_palm and (bool(toks & {"climb", "scale", "ascend", "up", "top", "കയറൂ", "കയറാൻ", "കയറ്റ"}) or any(k in norm for k in ("കയറ", "മുകളിൽ കയ"))):
        return "step", _mk(step_id, "world_climb_palm", {}, lang, tier=1), "", 0.94
    if norm in ("climb", "climb it", "climb up", "കയറൂ", "കയറാൻ"):
        if "world_goto" in prev_actions or "palm" in full_norm or "coconut" in full_norm or "tree" in full_norm:
            return "step", _mk(step_id, "world_climb_palm", {}, lang, tier=1), "", 0.90
        return "clarify", None, ("ഏത് മരത്തിലാണ് കയറേണ്ടത്?" if lang == "ml" else "Which tree or object should I climb?"), 0.85

    # 8. Planets & Go to Sky / Space
    auto_ret = any(k in norm for k in ("come back", "and back", "round trip", "return back", "പോയിട്ട് വര"))
    planet = None
    if bool(toks & {"mars", "ചൊവ്വ"}) or "ചൊവ്വ" in norm:
        planet = "mars"
    elif bool(toks & {"saturn", "ശനി"}) or "ശനി" in norm:
        planet = "saturn"
    elif bool(toks & {"moon", "ചന്ദ്രൻ", "ചന്ദ്രനിൽ"}) and not bool(toks & {"telescope", "observe", "look", "watch"}):
        planet = "moon"
    elif "earth" in toks and bool(toks & {"orbit", "go", "fly", "travel", "visit", "rocket", "spaceship"}):
        planet = "earth"
    if planet is not None and (bool(toks & {"go", "fly", "travel", "visit", "trip", "take", "head", "board", "launch", "orbit", "send", "mars", "saturn"}) or any(k in norm for k in ("പോക", "പോ", "കയറ", "യാത്ര")) or norm in ("mars", "saturn", "moon")):
        return "step", _mk(step_id, "world_go_space", {"planet": planet, "auto_return": auto_ret}, lang, tier=1), "", 0.94

    has_space_noun = bool(toks & {"space", "sky", "cosmos", "universe", "stars", "orbit", "spaceship", "rocket"}) or any(
        k in norm for k in ("ആകാശ", "സ്പേസ", "ബഹിരാകാശ", "റോക്കറ്റ്")
    )
    if has_space_noun and not any(k in norm for k in ("disk space", "storage space", "free space", "backspace", "my space", "hard disk")):
        if bool(toks & {"go", "fly", "travel", "take", "board", "enter", "get", "ascend", "head", "launch", "jump", "ride", "mode", "show", "open", "want", "trip", "up", "send", "look", "watch", "see", "view", "visit"}) or any(
            k in norm for k in ("പോക", "പോ", "കയറ", "ആകാശത്ത", "സ്പേസില", "സ്പേസിൽ", "ബഹിരാകാശത്ത")
        ) or len(toks) <= 2:
            return "step", _mk(step_id, "world_go_space", {"planet": "earth", "auto_return": auto_ret}, lang, tier=1), "", 0.93

    # 9. Character world tasks (fish, sit, stand, drive, plant, dig, door, weather, time, goto, wave, rl, inside)
    if bool(toks & {"fish", "fishing", "angling"}) or any(k in norm for k in ("മീൻ പിട", "ചൂണ്ട")):
        return "step", _mk(step_id, "world_fish", {}, lang, tier=1), "", 0.94
    if (bool(toks & {"sit", "seat", "chair"}) and not bool(toks & {"website", "site"})) or any(k in norm for k in ("കസേര", "ഇരിക്ക", "ഇരിക്ക്")):
        if not bool(toks & {"stand", "leave", "get"}) or "chair" in toks or "sit" in toks:
            if "desk" in toks:
                return "step", _mk(step_id, "world_goto", {"target": "desk"}, lang, tier=1), "", 0.92
            return "step", _mk(step_id, "world_sit_chair", {}, lang, tier=1), "", 0.93
    if any(k in norm for k in ("stand up", "get up", "leave chair", "എഴുന്നേൽ")) or norm == "stand":
        return "step", _mk(step_id, "world_stand_up", {}, lang, tier=1), "", 0.93
    if bool(toks & {"car", "suv", "vehicle", "കാർ", "വണ്ടി"}) and bool(toks & {"drive", "start", "move", "ride", "take", "run", "ഓടിക്ക"}):
        return "step", _mk(step_id, "world_drive_car", {}, lang, tier=1), "", 0.93
    if (bool(toks & {"plant", "grow", "sapling", "seed", "plants"}) and bool(toks & {"tree", "trees", "plant", "plants", "flower", "seed", "sapling", "one", "some", "garden"})) or any(k in norm for k in ("മരം നട", "ചെടി നട", "തൈ നട", "നടാൻ")):
        return "step", _mk(step_id, "world_plant", {}, lang, tier=1), "", 0.92
    if (bool(toks & {"dig", "digging", "chop", "mine", "hoe", "pickaxe", "axe"}) or any(k in norm for k in ("മഴു", "കിള", "വെട്ടൂ"))) and not bool(toks & {"back", "away", "drop", "stop", "തിരിച്ചു", "തിരിച്ച്"}):
        return "step", _mk(step_id, "world_dig", {}, lang, tier=1), "", 0.92
    if bool(toks & {"door", "വാതിൽ"}) and bool(toks & {"open", "close", "shut", "unlock", "തുറ", "അട"}):
        is_open = not bool(toks & {"close", "shut", "അട"})
        return "step", _mk(step_id, "world_door", {"open": is_open}, lang, tier=1), "", 0.94
    if any(k in norm for k in ("clear weather", "stop rain", "stop snow", "തെളിഞ്ഞ")):
        return "step", _mk(step_id, "world_weather", {"mode": "clear"}, lang, tier=1), "", 0.92
    if bool(toks & {"snow", "snowfall", "snowing", "മഞ്ഞ്", "സ്നോ"}) and not bool(toks & {"village", "world"}):
        return "step", _mk(step_id, "world_weather", {"mode": "snow"}, lang, tier=1), "", 0.90
    if bool(toks & {"rain", "raining", "rainfall", "മഴ"}) and not bool(toks & {"how", "will", "tomorrow"}):
        return "step", _mk(step_id, "world_weather", {"mode": "rain"}, lang, tier=1), "", 0.88
    if bool(toks & {"night", "starry", "രാത്രി"}) and bool(toks & {"mode", "make", "set", "switch", "turn", "night", "രാത്രിയാക്കൂ"}):
        if len(toks) <= 4 or bool(toks & {"mode", "make", "set", "switch", "turn"}):
            return "step", _mk(step_id, "world_time_of_day", {"mode": "night"}, lang, tier=1), "", 0.90
    if bool(toks & {"sunset", "evening", "golden", "വൈകുന്നേരമാക്കൂ"}) and bool(toks & {"mode", "make", "set", "switch", "turn", "hour", "sunset"}):
        return "step", _mk(step_id, "world_time_of_day", {"mode": "sunset"}, lang, tier=1), "", 0.90
    if bool(toks & {"daylight", "daytime", "morning", "day", "പകലാക്കൂ"}) and bool(toks & {"mode", "make", "set", "switch", "turn", "bright"}):
        return "step", _mk(step_id, "world_time_of_day", {"mode": "day"}, lang, tier=1), "", 0.90
    if any(k in norm for k in ("wave hand", "wave at me", "give me a wave", "say hi wave", "കൈ വീശ")) or norm == "wave":
        return "step", _mk(step_id, "world_wave", {}, lang, tier=1), "", 0.93
    if any(k in norm for k in ("auto patrol", "start patrol", "rl mode", "autonomous mode", "auto mode")):
        return "step", _mk(step_id, "world_rl", {"enabled": True}, lang, tier=1), "", 0.90
    if any(k in norm for k in ("stop patrol", "manual mode", "stop rl")):
        return "step", _mk(step_id, "world_rl", {"enabled": False}, lang, tier=1), "", 0.90
    # Desktop wallpaper (checked before "desk" substring inside "world_inside"!)
    if (
        bool(toks & {"wallpaper", "വാൾപേപ്പർ", "വാൾപേപ്പ"})
        or "വാൾപേപ്പർ" in norm
        or ("desktop" in toks and "background" in toks)
    ):
        return "step", _mk(step_id, "set_wallpaper", {"path": ""}, lang, tier=1), "", 0.94

    if any(k in norm for k in ("inside view", "look inside", "show interior", "go inside", "enter house", "enter villa", "desk", "അകത്തേക്ക് പോ", "ഡെസ്കിൽ")):
        target = "desk" if ("desk" in toks or "go" in toks or "enter" in toks or "അകത്തേക്ക്" in norm) else ""
        if target:
            return "step", _mk(step_id, "world_goto", {"target": "desk"}, lang, tier=1), "", 0.90
        return "step", _mk(step_id, "world_inside", {"enabled": True}, lang, tier=1), "", 0.90
    if bool(toks & {"lake", "pond", "water", "തടാക", "കുള"}) and bool(toks & {"go", "walk", "visit", "head", "show", "see", "to", "തടാകത്തിലേക്ക്", "കുളത്തിലേക്ക്"}):
        return "step", _mk(step_id, "world_goto", {"target": "pond"}, lang, tier=1), "", 0.90
    if bool(toks & {"farm", "farms", "crops", "garden", "കൃഷി", "പൂന്തോട്ട"}) and bool(toks & {"go", "walk", "visit", "head", "show", "check", "see", "to", "കൃഷിയിടത്തിലേക്ക്", "പൂന്തോട്ടത്തിലേക്ക്"}):
        return "step", _mk(step_id, "world_goto", {"target": "garden"}, lang, tier=1), "", 0.90

    # Generic walk-to-any-object / face / touch (resolved dynamically from worldLayout.ts!)
    if bool(toks & {"walk", "go", "approach", "touch", "reach", "visit", "head"}) and bool(toks & {"windmill", "barn", "silo", "cabin", "house", "villa", "bar", "table", "sofa", "bookcase", "shelf", "christmas", "xmas", "suv", "rocks", "steampunk", "rocket", "spaceship"}):
        for obj_key in ("steampunk bar", "open barn", "small barn", "christmas tree", "xmas tree", "sports car", "tea table", "windmill", "barn", "silo", "cabin", "sofa", "table", "bookcase", "shelf", "suv", "rocks", "villa", "house"):
            if obj_key in norm:
                return "step", _mk(step_id, "world_goto_object", {"target": obj_key}, lang, tier=1), "", 0.92

    # 10. System telemetry: screenshot, volume, time, date, battery, GPU/CPU/RAM, status
    if bool(toks & {"screenshot", "snap", "capture", "സ്ക്രീൻഷോട്ട്"}) or (
        bool(toks & {"photo", "picture", "image", "capture", "grab"}) and "screen" in toks
    ):
        return "step", _mk(step_id, "screenshot", {}, lang, tier=0), "", 0.95

    has_vol_noun = bool(toks & {"volume", "sound", "audio", "speaker", "speakers"}) or any(k in norm for k in ("ശബ്ദ", "സൗണ്ട്"))
    if bool(toks & {"mute", "unmute", "silent", "silence"}) or "മ്യൂട്ട്" in norm or (has_vol_noun and bool(toks & {"zero", "off", "0"})):
        return "step", _mk(step_id, "media_volume", {"action": "mute", "steps": 1}, lang, tier=1), "", 0.95
    if has_vol_noun and (bool(toks & {"up", "more", "higher", "increase", "raise", "louder", "loud", "boost", "plus", "max", "high"}) or any(k in norm for k in ("കൂട്ട", "കൂട്ട്", "കൂട്ടി"))):
        return "step", _mk(step_id, "media_volume", {"action": "volume_up", "steps": 4}, lang, tier=1), "", 0.94
    if has_vol_noun and (bool(toks & {"down", "less", "lower", "decrease", "reduce", "quieter", "quiet", "low", "soft", "minus", "drop"}) or any(k in norm for k in ("കുറ", "കുറയ്", "കുറക്ക"))):
        return "step", _mk(step_id, "media_volume", {"action": "volume_down", "steps": 4}, lang, tier=1), "", 0.94
    if norm in ("louder", "quieter", "turn it up", "turn it down"):
        act = "volume_up" if norm in ("louder", "turn it up") else "volume_down"
        return "step", _mk(step_id, "media_volume", {"action": act, "steps": 4}, lang, tier=1), "", 0.90

    if bool(toks & {"battery", "charge", "charging", "percent", "percentage", "power"}) or any(k in norm for k in ("ബാറ്ററി", "ചാർജ്")):
        if not bool(toks & {"timer", "mode", "plan", "volume"}) and (
            bool(toks & {"battery", "charge", "charging"})
            or ("power" in toks and bool(toks & {"percent", "percentage", "left", "status", "level"}))
            or any(k in norm for k in ("ബാറ്ററി", "ചാർജ്"))
        ):
            return "step", _mk(step_id, "system_battery", {}, lang, tier=0), "", 0.94

    if bool(toks & {"gpu", "vram", "graphics", "cuda", "workload", "temperature", "temp", "cpu", "ram", "memory", "ജിപിയു", "റാം", "സിപിയു"}) and not bool(toks & {"open", "install", "download", "buy"}):
        return "step", _mk(step_id, "system_gpu", {}, lang, tier=0), "", 0.93

    if any(k in norm for k in ("system status", "laptop status", "pc status", "computer status", "health check", "സിസ്റ്റം സ്റ്റാറ്റസ്")):
        return "step", _mk(step_id, "system_status", {}, lang, tier=0), "", 0.95

    if (bool(toks & {"date", "weekday", "day", "തീയതി", "ദിവസം"}) and bool(toks & {"today", "todays", "today's", "current", "now", "whats", "what", "tell", "say", "show", "ഏത്", "എത്ര", "ഇന്നത്തെ"})) and "day mode" not in norm:
        return "step", _mk(step_id, "system_date", {}, lang, tier=0), "", 0.93

    if (bool(toks & {"time", "clock"}) or "സമയം" in norm or "സമയമെത്ര" in norm) and not bool(toks & {"timer", "first", "next", "same", "night", "day", "sunset", "open", "watch", "full"}):
        if len(toks) <= 7 and (bool(toks & {"what", "whats", "tell", "say", "show", "current", "now", "clock", "late", "time"}) or any(k in norm for k in ("സമയം", "സമയമെത്ര", "എത്ര", "എന്താ"))):
            return "step", _mk(step_id, "system_time", {}, lang, tier=0), "", 0.94

    # 11. Developer VS Code workflows (multi-step real plan; honestly marks Phase 5 UIA-only steps)
    if any(k in norm for k in ("create folder", "make folder", "new folder", "make a folder", "create a folder", "create directory")):
        m_f = re.search(r"(?:called|named|name)\s+([A-Za-z0-9_\-.]+)", raw_clause, re.IGNORECASE)
        fname = m_f.group(1) if m_f else "oryon_project"
        return "step", _mk(step_id, "dev_create_folder", {"name": fname}, lang, tier=1, note="phase5_uia"), "", 0.92
    if any(k in norm for k in ("write code", "write this code", "write python", "write a script", "write script", "write hello", "make python file", "create python file", "type code", "write program")):
        m_code = re.search(r"(?:code|script|file|program)\s*[:\-]?\s*(.+)$", raw_clause, re.IGNORECASE)
        snippet = m_code.group(1).strip() if m_code else raw_clause
        return "step", _mk(step_id, "dev_write_code", {"code": snippet, "filename": "main.py"}, lang, tier=1, note="phase5_uia"), "", 0.90
    if norm in ("run it", "run that", "run code", "run the code", "run the file", "run script", "execute it", "execute code") or ("run" in toks and bool(toks & {"code", "script", "program", "file", "it"}) and "scan" not in toks):
        return "step", _mk(step_id, "dev_run_code", {"filename": "main.py"}, lang, tier=1, note="phase5_uia"), "", 0.89

    # 12. Phase 5 OS workflows (honest planning + clear status instead of fake success!)
    if any(k in norm for k in ("lenovo vantage", "vantage scan")) or ("vantage" in toks and "scan" in toks):
        return "step", _mk(step_id, "os_vantage_scan", {}, lang, tier=1, note="phase5_uia"), "", 0.92
    if "copilot" in toks and bool(toks & {"ask", "question", "tell", "search", "say"}):
        q = _strip_leading_verb_noise(raw_clause, ("ask", "copilot", "microsoft", "windows", "question", "to", "please", "tell", "say"))
        if not q:
            return "clarify", None, ("കോപൈലറ്റിനോട് എന്താണ് ചോദിക്കേണ്ടത്?" if lang == "ml" else "What question should I ask Copilot?"), 0.88
        return "step", _mk(step_id, "os_copilot_ask", {"question": q}, lang, tier=1, note="phase5_uia"), "", 0.92
    if bool(toks & {"install", "download", "dowload"}) and bool(toks & {"store", "microsoft", "winget", "app", "apps", "from"}):
        q = _strip_leading_verb_noise(raw_clause, ("download", "install", "from", "microsoft", "store", "windows", "winget", "app", "the", "please", "can", "you"))
        if not q:
            return "clarify", None, ("മൈക്രോസോഫ്റ്റ് സ്റ്റോറിൽ നിന്ന് ഏത് ആപ്പാണ് ഇൻസ്റ്റാൾ ചെയ്യേണ്ടത്?" if lang == "ml" else "Which app should I install from Microsoft Store?"), 0.90
        return "step", _mk(step_id, "os_store_install", {"app_name": q}, lang, tier=2, note="phase5_uia"), "", 0.91
    if bool(toks & {"copy", "paste"}) and bool(toks & {"file", "folder", "explorer", "desktop", "downloads", "documents"}):
        return "clarify", None, (
            "ഏത് ഫയൽ ആണ് എവിടേക്കാണ് കോപ്പി ചെയ്യേണ്ടത്?"
            if lang == "ml"
            else "Which exact file should I copy, and which destination folder should I paste it into?"
        ), 0.86

    # 13. Send Email / Send WhatsApp (clarify if missing recipient or message!)
    if bool(toks & {"email", "mail", "gmail", "മെയിൽ", "ഇമെയിൽ"}) and (bool(toks & {"send", "compose", "write", "draft"}) or any(k in norm for k in ("അയ", "അയ്ക്ക"))):
        m_to = re.search(r"\bto\s+([^\s,;]+@[^\s,;]+|[A-Za-z][A-Za-z0-9._\s]{1,30}?)(?=\s+(?:about|subject|saying|say|with|that|body)\b|$)", raw_clause, re.IGNORECASE)
        m_body = re.search(r"\b(?:saying|say|body|message|text)\s+(.+)$", raw_clause, re.IGNORECASE)
        m_subj = re.search(r"\b(?:about|subject)\s+(.+?)(?=\s+(?:saying|say|body)\b|$)", raw_clause, re.IGNORECASE)
        rec = m_to.group(1).strip() if m_to else ""
        subj = m_subj.group(1).strip() if m_subj else ""
        body = m_body.group(1).strip() if m_body else ""
        if not rec or not body:
            q_ml = "ആർക്കാണ് മെയിൽ അയയ്ക്കേണ്ടത്, എന്താണ് സന്ദേശം?"
            q_en = (
                f"What should I write in the email to {rec}?"
                if rec and not body
                else "Who should I send the email to, and what should it say?"
            )
            return "clarify", None, (q_ml if lang == "ml" else q_en), 0.90
        return "step", _mk(step_id, "send_email", {"recipient": rec, "subject": subj, "body": body}, lang, tier=2), "", 0.92

    if bool(toks & {"whatsapp", "വാട്സ്ആപ്പ്", "വാട്സ്"}) and (bool(toks & {"send", "message", "msg", "text", "chat"}) or "അയ" in norm):
        is_first_chat = "first" in toks and "chat" in toks
        m_to = re.search(r"\bto\s+(the\s+first\s+whatsapp\s+chat|first\s+chat|[A-Za-z][A-Za-z0-9._\s]{1,30}?)(?=\s+(?:saying|say|text|message|that)\b|$)", raw_clause, re.IGNORECASE)
        m_msg = re.search(r"\b(?:saying|say|text|message)\s+(.+)$", raw_clause, re.IGNORECASE)
        rec = "first WhatsApp chat" if is_first_chat else (m_to.group(1).strip() if m_to else "")
        body = m_msg.group(1).strip() if m_msg else ""
        if not rec or not body:
            q_en = (
                f"What message should I send to {rec} on WhatsApp?"
                if rec and not body
                else "Which WhatsApp contact should I message, and what should I say?"
            )
            q_ml = "വാട്സ്ആപ്പിൽ ആർക്കാണ് സന്ദേശം അയയ്ക്കേണ്ടത്, എന്താണ് എഴുതേണ്ടത്?"
            return "clarify", None, (q_ml if lang == "ml" else q_en), 0.90
        return "step", _mk(step_id, "send_whatsapp", {"recipient": rec, "message": body}, lang, tier=2), "", 0.92

    if norm in ("send a message", "send message", "send text", "text someone", "message someone"):
        return "clarify", None, ("ആർക്കാണ് സന്ദേശം അയയ്ക്കേണ്ടത്, എന്താണ് പറയേണ്ടത്?" if lang == "ml" else "Who should I message, which app, and what should I say?"), 0.88

    # 14. Web search (YouTube & Wikipedia handled earlier above planet_trip)
    ml_search_hit = any(k in norm for k in ("സേർച്ച്", "സെർച്ച്", "ഗൂഗിളിൽ", "ഗൂഗിൾ", "തിരയൂ", "തിരയ"))
    if (bool(toks & {"search", "google", "lookup"}) or ml_search_hit) and not bool(toks & {"file", "files", "folder", "youtube", "wikipedia", "mail", "email"}):
        q = _strip_leading_verb_noise(raw_clause, ("open", "browser", "search", "google", "look", "up", "find", "for", "on", "web", "internet", "online", "give", "me", "best", "link", "please", "the", "and"))
        q = re.sub(r"(ഗൂഗിളിൽ|ഗൂഗിൾ|സേർച്ച്|സെർച്ച്|തിരയൂ|തിരയ|ചെയ്യൂ|ചെയ്യ്|ചെയ്യാൻ|ഒന്ന്|വെബിൽ|ഇന്റർനെറ്റിൽ)", " ", q)
        q = re.sub(r"\s+", " ", q).strip(" .,!?")
        if not q:
            return "clarify", None, ("വെബിൽ എന്താണ് തിരയേണ്ടത്?" if lang == "ml" else "What should I search for online?"), 0.88
        return "step", _mk(step_id, "web_search", {"query": q}, lang, tier=0), "", 0.88

    # 17. HUD scenes
    scene_map = [
        (("neural lab", "ന്യൂറൽ ലാബ്"), "neural", ""),
        (("mail flow", "മെയിൽ ഫ്ലോ"), "mail", ""),
        (("math lab", "ഗണിത ലാബ്"), "math", ""),
        (("solar system", "സൗരയൂഥം"), "solar", ""),
        (("earth hologram", "show earth", "ഭൂമി കാണിക്ക"), "earth", "Earth"),
        (("telemetry", "ടെലിമെട്രി"), "telemetry", ""),
        (("core reactor",), "core", ""),
    ]
    for keys, sc, tgt in scene_map:
        if any(k in norm for k in keys):
            return "step", _mk(step_id, "hud_scene", {"scene": sc, "target": tgt}, lang, tier=1), "", 0.92

    # 18. Open / Close any app (runtime-discovered!)
    if bool(toks & {"close", "quit", "exit", "kill", "അടയ്", "ക്ലോസ്"}) and not bool(toks & {"space", "station", "door", "app"}):
        det = _detect_app(norm)
        if det:
            return "step", _mk(step_id, "close_app", {"app_name": det[0]}, lang, tier=1), "", 0.90
        rem = _strip_leading_verb_noise(raw_clause, ("close", "quit", "exit", "kill", "app", "application", "window", "the", "please"))
        if rem and rem not in ("it", "that", "this"):
            return "step", _mk(step_id, "close_app", {"app_name": rem}, lang, tier=1), "", 0.82
        return "clarify", None, ("ഏത് ആപ്പാണ് അടയ്ക്കേണ്ടത്?" if lang == "ml" else "Which app should I close?"), 0.85

    open_verbs = {"open", "launch", "start", "bring", "run", "tuറക്കൂ", "തുറക്കൂ", "തുറക്ക്", "തുറ", "എടുക്കൂ", "എടുക്ക്", "ഓപ്പൺ"}
    if bool(toks & open_verbs) or any(k in norm for k in ("തുറ", "ഓപ്പൺ", "എടുക്കൂ", "എടുക്ക്")):
        det = _detect_app(norm)
        if det:
            return "step", _mk(step_id, "open_app", {"app_name": det[0], "label": det[1]}, lang, tier=1), "", 0.94
        rem = _strip_leading_verb_noise(raw_clause, ("open", "launch", "start", "run", "bring", "up", "app", "application", "program", "software", "window", "the", "a", "my", "please", "can", "you", "തുറക്കൂ", "തുറക്ക്", "ഓപ്പൺ", "എടുക്കൂ"))
        if not rem or rem.lower() in ("it", "that", "this", "something", "anything", "one"):
            return "clarify", None, ("ഏത് ആപ്പാണ് തുറക്കേണ്ടത്?" if lang == "ml" else "Which app would you like me to open?"), 0.90
        # Ignore vague "start it" / "run it"
        if rem.lower() in ("it", "that", "this"):
            return "clarify", None, ("എന്താണ് തുടങ്ങേണ്ടത്?" if lang == "ml" else "What would you like me to start?"), 0.86
        return "step", _mk(step_id, "open_app", {"app_name": rem, "label": rem.title()}, lang, tier=1), "", 0.84

    # 19. Bare vague commands that genuinely need clarification
    if norm in ("do it", "do that", "play", "play it", "send", "delete", "delete file", "delete the file", "copy", "copy file", "search", "open"):
        qs = {
            "open": "Which app would you like me to open?",
            "play": "What should I play, and on which app?",
            "play it": "Which video or song should I play?",
            "send": "Who should I send to, and what should I say?",
            "search": "What should I search for?",
            "delete": "Which file should I delete?",
            "delete file": "Which exact file should I delete?",
            "delete the file": "Which exact file should I delete?",
            "copy": "Which file should I copy, and where should I paste it?",
            "copy file": "Which file should I copy, and where should I paste it?",
            "do it": "Which exact action should I run?",
            "do that": "Which exact action should I run?",
        }
        return "clarify", None, qs.get(norm, "What exactly should I do?"), 0.88

    # 20. Direct app name alone without verb (e.g. "calculator", "notepad")
    if len(toks) <= 2:
        det = _detect_app(norm)
        if det and norm not in ("clock", "store", "files"):
            return "step", _mk(step_id, "open_app", {"app_name": det[0], "label": det[1]}, lang, tier=1), "", 0.82

    return "none", None, "", 0.0


def looks_actionable(text: str) -> bool:
    """Return True when an utterance likely requests an action rather than open-ended chat."""
    norm = normalize_for_intent(text)
    if norm.startswith(_PURE_CHAT_STARTERS):
        return False
    toks = _tokens(norm)
    return bool(toks & _ACTION_HINT_WORDS) or any(k in norm for k in ("തുറ", "കയറ", "പറിക്ക", "തേങ്ങ", "സ്പേസ", "മഴു", "കാർ", "വാതിൽ", "നിർത്ത", "യൂട്യൂബ്", "മെയിൽ", "വാട്സ്"))


def build_ack_text(steps: list[PlanStep], lang: str) -> str:
    if not steps:
        return ""
    if len(steps) == 1:
        return f"ശരി, {steps[0].label}." if lang == "ml" else f"On it: {steps[0].label}."
    first_lbl = steps[0].label
    return (
        f"ശരി, {len(steps)} പടികൾ തുടങ്ങുന്നു: ആദ്യം {first_lbl}."
        if lang == "ml"
        else f"Got it, running {len(steps)} steps. Starting with: {first_lbl}."
    )


def plan_utterance(text: str, language_override: str = "auto") -> ActionPlan:
    """Parse any free-form English, Manglish, or Malayalam utterance into an ActionPlan."""
    heard = nfc((text or "").strip())
    ml_script = has_malayalam(heard)
    lang = "ml" if (language_override == "ml" or (language_override == "auto" and ml_script)) else "en"
    if not heard:
        return ActionPlan(heard="", language=lang, mode="clarify", clarify_question="What would you like me to do?", confidence=0.0)

    full_norm = normalize_for_intent(heard)
    clauses = split_clauses(heard)
    steps: list[PlanStep] = []
    prev_actions: set[str] = set()
    confs: list[float] = []
    clarify_q = ""

    for cl in clauses:
        kind, step, cq, conf = _classify_clause(cl, full_norm, lang, len(steps) + 1, prev_actions)
        if kind == "cancel":
            # A standalone stop/cancel in any utterance immediately cancels
            if len(clauses) == 1 or len(steps) == 0:
                return ActionPlan(
                    heard=heard,
                    language=lang,
                    mode="cancel",
                    ack_text="നിർത്തി." if lang == "ml" else "Stopped.",
                    confidence=1.0,
                    source="semantic",
                )
            # If user chained "open youtube, stop", still cancel cleanly
            return ActionPlan(
                heard=heard,
                language=lang,
                mode="cancel",
                ack_text="നിർത്തി." if lang == "ml" else "Cancelled.",
                confidence=0.98,
                source="semantic",
            )
        if kind == "clarify":
            clarify_q = cq
            confs.append(conf)
            break
        if kind == "step" and step is not None:
            # Avoid emitting duplicate identical back-to-back steps
            if steps and steps[-1].action == step.action and steps[-1].args == step.args:
                continue
            steps.append(step)
            prev_actions.add(step.action)
            confs.append(conf)

    if clarify_q and not steps:
        return ActionPlan(
            heard=heard,
            language=lang,
            mode="clarify",
            clarify_question=clarify_q,
            confidence=min(confs) if confs else 0.85,
            source="semantic",
        )

    if steps:
        avg_conf = sum(confs) / len(confs)
        return ActionPlan(
            heard=heard,
            language=lang,
            mode="execute",
            steps=steps,
            ack_text=build_ack_text(steps, lang),
            clarify_question=clarify_q,
            confidence=avg_conf,
            source="semantic",
        )

    return ActionPlan(
        heard=heard,
        language=lang,
        mode="chat",
        confidence=0.0,
        source="chat",
    )


def plan_from_llm_json(heard: str, lang: str, raw_json: dict[str, Any]) -> ActionPlan | None:
    """Validate and convert structured JSON returned by the local LLM planner fallback."""
    if not isinstance(raw_json, dict):
        return None
    mode = str(raw_json.get("mode", "")).strip().lower()
    conf = float(raw_json.get("confidence", 0.0) or 0.0)
    if mode == "cancel":
        return ActionPlan(
            heard=heard,
            language=lang,
            mode="cancel",
            ack_text="നിർത്തി." if lang == "ml" else "Stopped.",
            confidence=max(conf, 0.8),
            source="llm_planner",
        )
    if mode == "clarify":
        q = str(raw_json.get("clarify_question", "")).strip()
        if q:
            return ActionPlan(
                heard=heard,
                language=lang,
                mode="clarify",
                clarify_question=q,
                confidence=conf,
                source="llm_planner",
            )
    if mode not in ("cancel", "clarify", "chat") and conf >= 0.55:
        raw_steps = raw_json.get("steps") or []
        if not raw_steps and mode in ACTION_CATALOG:
            raw_steps = [{"action": mode, "args": {}}]
        steps: list[PlanStep] = []
        for idx, item in enumerate(raw_steps[:6], start=1):
            if not isinstance(item, dict):
                continue
            act = str(item.get("action", "")).strip()
            if act not in ACTION_CATALOG:
                continue
            args = item.get("args") if isinstance(item.get("args"), dict) else {}
            tier = 2 if act in ("send_email", "send_whatsapp", "os_store_install") else (0 if act.startswith("system_") or act in ("creator_identity", "greeting", "screenshot", "web_search") else 1)
            note = "phase5_uia" if act.startswith(("dev_", "os_")) else ""
            steps.append(_mk(idx, act, args, lang, tier=tier, note=note))
        if steps:
            return ActionPlan(
                heard=heard,
                language=lang,
                mode="execute",
                steps=steps,
                ack_text=build_ack_text(steps, lang),
                confidence=conf,
                source="llm_planner",
            )
    return None
