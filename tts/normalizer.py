"""Bilingual Malayalam/English text normalization & script segmentation for TTS."""

from __future__ import annotations

import re
import unicodedata


MALAYALAM_RE = re.compile(r"[\u0D00-\u0D7F]")
LATIN_RE = re.compile(r"[A-Za-z]")
URL_RE = re.compile(r"https?://\S+")
MARKDOWN_RE = re.compile(r"[*_`#~>\[\]]")

# Common English words inside Malayalam speech mapped to Malayalam script for IndicF5 fluency
ENGLISH_TO_ML_PHONETIC: dict[str, str] = {
    "youtube": "യൂട്യൂബ്",
    "whatsapp": "വാട്സ്ആപ്പ്",
    "gmail": "ജിമെയിൽ",
    "mail": "മെയിൽ",
    "email": "ഇമെയിൽ",
    "chrome": "ക്രോം",
    "edge": "എഡ്ജ്",
    "steam": "സ്റ്റീം",
    "vscode": "വി എസ് കോഡ്",
    "code": "കോഡ്",
    "oryon": "ഓറിയോൺ",
    "ahmad": "അഹ്മദ്",
    "battery": "ബാറ്ററി",
    "percent": "ശതമാനം",
    "timer": "ടൈമർ",
    "reminder": "ഓർമ്മപ്പെടുത്തൽ",
    "ok": "ശരി",
    "okay": "ശരി",
    "wifi": "വൈഫൈ",
    "internet": "ഇന്റർനെറ്റ്",
    "network": "നെറ്റ്‌വർക്ക്",
    "system": "സിസ്റ്റം",
    "status": "സ്റ്റാറ്റസ്",
    "online": "ഓൺലൈൻ",
    "offline": "ഓഫ്‌ലൈൻ",
    "space": "സ്‌പേസ്",
    "village": "വില്ലേജ്",
    "world": "വേൾഡ്",
    "gpu": "ജി പി യു",
    "cpu": "സി പി യു",
    "ram": "റാം",
    "vram": "വി റാം",
    "gb": "ജി ബി",
    "mb": "എം ബി",
    "mbps": "എം ബി പി എസ്",
    "am": "എ എം",
    "pm": "പി എം",
    "hud": "എച്ച് യു ഡി",
    "ai": "എ ഐ",
    "ui": "യു ഐ",
    "fps": "എഫ് പി എസ്",
    "windows": "വിൻഡോസ്",
    "ac": "എ സി",
    "temp": "താപനില",
    "hello": "ഹലോ",
    "sorry": "ക്ഷമിക്കണം",
}

ML_DIGITS = {
    0: "പൂജ്യം",
    1: "ഒന്ന്",
    2: "രണ്ട്",
    3: "മൂന്ന്",
    4: "നാല്",
    5: "അഞ്ച്",
    6: "ആറ്",
    7: "ഏഴ്",
    8: "എട്ട്",
    9: "ഒൻപത്",
    10: "പത്ത്",
    11: "പതിനൊന്ന്",
    12: "പന്ത്രണ്ട്",
    15: "പതിനഞ്ച്",
    20: "ഇരുപത്",
    30: "മുപ്പത്",
    40: "നാല്പത്",
    50: "അൻപത്",
    60: "അറുപത്",
    70: "എഴുപത്",
    80: "എൺപത്",
    90: "തൊണ്ണൂറ്",
    100: "നൂറ്",
}

EN_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
           "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
EN_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def int_to_english(n: int) -> str:
    if n < 0:
        return "minus " + int_to_english(-n)
    if n < 20:
        return EN_ONES[n]
    if n < 100:
        t, r = divmod(n, 10)
        return EN_TENS[t] + (f" {EN_ONES[r]}" if r else "")
    if n < 1000:
        h, r = divmod(n, 100)
        return f"{EN_ONES[h]} hundred" + (f" {int_to_english(r)}" if r else "")
    if n < 1_000_000:
        k, r = divmod(n, 1000)
        return f"{int_to_english(k)} thousand" + (f" {int_to_english(r)}" if r else "")
    return str(n)


def int_to_malayalam(n: int) -> str:
    if n in ML_DIGITS:
        return ML_DIGITS[n]
    if n < 0:
        return "മൈനസ് " + int_to_malayalam(-n)
    if 13 <= n <= 19:
        return "പതി" + ML_DIGITS[n - 10]
    if 21 <= n <= 99:
        tens = (n // 10) * 10
        ones = n % 10
        return f"{ML_DIGITS.get(tens, str(tens))} {ML_DIGITS.get(ones, str(ones))}"
    if 101 <= n <= 999:
        h = n // 100
        r = n % 100
        prefix = "നൂറ്റി" if h == 1 else f"{ML_DIGITS[h]} നൂറ്റി"
        return prefix + (f" {int_to_malayalam(r)}" if r else "")
    return " ".join(ML_DIGITS.get(int(ch), ch) for ch in str(n))


def detect_language(text: str) -> str:
    ml_count = len(MALAYALAM_RE.findall(text))
    lat_count = len(LATIN_RE.findall(text))
    if ml_count > 0 and lat_count == 0:
        return "ml"
    if ml_count >= max(3, lat_count // 3):
        return "ml"
    return "en"


def clean_spoken_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = URL_RE.sub("", text)
    text = MARKDOWN_RE.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def normalize_for_tts(text: str, lang: str = "auto") -> tuple[str, str]:
    """Strip non-spoken tokens, expand numerals/symbols, and return (clean_text, resolved_lang)."""
    cleaned = clean_spoken_text(text)
    if not cleaned:
        return "", "en"
    resolved = detect_language(cleaned) if lang == "auto" else lang

    if resolved == "ml":
        cleaned = cleaned.replace("%", " ശതമാനം").replace("°C", " ഡിഗ്രി സെൽഷ്യസ്").replace("+", " പ്ലസ് ").replace("=", " സമം ")
        # Replace known embedded English words with Malayalam script phonetics for IndicF5
        def _rep_word(m: re.Match[str]) -> str:
            w = m.group(0)
            return ENGLISH_TO_ML_PHONETIC.get(w.lower(), w)

        cleaned = re.sub(r"\b[A-Za-z]+\b", _rep_word, cleaned)
        cleaned = re.sub(r"\b\d+\b", lambda m: int_to_malayalam(int(m.group(0))), cleaned)
    else:
        cleaned = cleaned.replace("%", " percent").replace("°C", " degrees Celsius").replace("+", " plus ").replace("=", " equals ")
        cleaned = re.sub(r"\b\d+\b", lambda m: int_to_english(int(m.group(0))), cleaned)

    return re.sub(r"\s+", " ", cleaned).strip(), resolved


def split_script_segments(text: str) -> list[tuple[str, str]]:
    """Split mixed Malayalam/English sentence into contiguous (segment, 'ml'|'en') chunks."""
    cleaned = clean_spoken_text(text)
    if not cleaned:
        return []
    tokens = re.findall(r"[\u0D00-\u0D7F]+|[A-Za-z0-9']+|\s+|[^\s\u0D00-\u0D7FA-Za-z0-9']+", cleaned)
    segments: list[tuple[str, str]] = []
    cur_text = ""
    cur_lang: str | None = None

    for tok in tokens:
        if MALAYALAM_RE.search(tok):
            tlang = "ml"
        elif LATIN_RE.search(tok):
            tlang = "en"
        else:
            tlang = cur_lang or "en"

        if cur_lang is None or tlang == cur_lang:
            cur_text += tok
            cur_lang = tlang
        else:
            if cur_text.strip():
                segments.append((cur_text.strip(), cur_lang))
            cur_text = tok
            cur_lang = tlang

    if cur_text.strip() and cur_lang:
        segments.append((cur_text.strip(), cur_lang))
    return segments
