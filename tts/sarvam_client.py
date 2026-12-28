"""Sarvam AI Cloud client for ORYON (Bulbul TTS, Instant Voice Cloning, Saaras v4 STT, Translate, LID, 105B).

Design guarantees:
- Zero extra dependencies (uses httpx already installed in .venvs/core).
- NEVER logs, echoes, or returns SARVAM_API_KEY.
- Keeps local IndicF5 / Kokoro / Whisper / IndicConformer stack 100% intact:
  set ORYON_TTS_PROVIDER=local or ORYON_STT_PROVIDER=local in .env (or via API/voice) anytime.
- Disk phrase cache (data/tts_cache/sarvam/) cuts repeat latency to <5 ms and saves hackathon credits.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import time
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import httpx
import soundfile as sf

from core.config import ROOT_DIR

SARVAM_BASE_URL = "https://api.sarvam.ai"
CACHE_DIR = ROOT_DIR / "data" / "tts_cache" / "sarvam"
EVAL_REPORT_PATH = ROOT_DIR / "data" / "sarvam_eval_report.json"

SUPPORTED_LANGUAGES: dict[str, str] = {
    "ml": "ml-IN", "malayalam": "ml-IN", "ml-in": "ml-IN",
    "en": "en-IN", "english": "en-IN", "en-in": "en-IN",
    "hi": "hi-IN", "hindi": "hi-IN", "hi-in": "hi-IN",
    "ta": "ta-IN", "tamil": "ta-IN", "ta-in": "ta-IN",
    "te": "te-IN", "telugu": "te-IN", "te-in": "te-IN",
    "kn": "kn-IN", "kannada": "kn-IN", "kn-in": "kn-IN",
    "bn": "bn-IN", "bengali": "bn-IN", "bn-in": "bn-IN",
    "mr": "mr-IN", "marathi": "mr-IN", "mr-in": "mr-IN",
    "gu": "gu-IN", "gujarati": "gu-IN", "gu-in": "gu-IN",
    "pa": "pa-IN", "punjabi": "pa-IN", "pa-in": "pa-IN",
    "od": "od-IN", "or": "od-IN", "odia": "od-IN", "od-in": "od-IN",
}

DEFAULT_BULBUL_SPEAKERS: dict[str, dict[str, str]] = {
    "bulbul:v3": {"ml-IN": "gokul", "en-IN": "shubh", "default": "shubh"},
    "bulbul:v4-flash": {"ml-IN": "shubh_enhi_ads", "en-IN": "shubh_enhi_ads", "default": "shubh_enhi_ads"},
    "bulbul:v4-pro": {"ml-IN": "shubh_enhi_ads", "en-IN": "shubh_enhi_ads", "default": "shubh_enhi_ads"},
}


def normalize_lang_code(lang: str | None, fallback: str = "ml-IN") -> str:
    raw = (lang or "").strip().lower()
    if not raw or raw == "auto":
        return fallback
    return SUPPORTED_LANGUAGES.get(raw, lang if "-" in str(lang) else fallback)


def _read_dotenv_file(path: Path | None = None) -> dict[str, str]:
    p = path or (ROOT_DIR / ".env")
    if not p.exists():
        return {}
    out: dict[str, str] = {}
    for line in p.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def get_env_setting(name: str, default: str = "") -> str:
    """Read setting from live process env first, falling back to C:\\Assistant\\.env."""
    val = os.environ.get(name)
    if val is not None and val.strip() != "":
        return val.strip()
    return _read_dotenv_file().get(name, default).strip()


def update_runtime_mode(
    tts_provider: str | None = None,
    stt_provider: str | None = None,
    tts_model: str | None = None,
    use_clone: bool | None = None,
) -> dict[str, Any]:
    """Update live process env overrides (does not touch disk secrets or local voice files)."""
    if tts_provider in ("sarvam", "local"):
        os.environ["ORYON_TTS_PROVIDER"] = tts_provider
    if stt_provider in ("sarvam", "local"):
        os.environ["ORYON_STT_PROVIDER"] = stt_provider
    if tts_model in ("bulbul:v3", "bulbul:v4-flash", "bulbul:v4-pro"):
        os.environ["ORYON_SARVAM_TTS_MODEL"] = tts_model
    if use_clone is not None:
        os.environ["ORYON_SARVAM_USE_CLONE"] = "true" if use_clone else "false"
    return get_sarvam_status()


def get_sarvam_api_key() -> str:
    return get_env_setting("SARVAM_API_KEY", "")


def get_sarvam_tts_provider() -> str:
    return get_env_setting("ORYON_TTS_PROVIDER", "local").lower()


def get_sarvam_stt_provider() -> str:
    return get_env_setting("ORYON_STT_PROVIDER", "local").lower()


def get_sarvam_status() -> dict[str, Any]:
    key = get_sarvam_api_key()
    vid_ml = get_env_setting("ORYON_SARVAM_VOICE_ID_ML", "")
    vid_en = get_env_setting("ORYON_SARVAM_VOICE_ID_EN", "")
    cached = len(list(CACHE_DIR.glob("*.wav"))) if CACHE_DIR.is_dir() else 0
    return {
        "configured": bool(key),
        "tts_provider": get_sarvam_tts_provider(),
        "stt_provider": get_sarvam_stt_provider(),
        "tts_model": get_env_setting("ORYON_SARVAM_TTS_MODEL", "bulbul:v3"),
        "stt_model": get_env_setting("ORYON_SARVAM_STT_MODEL", "saaras:v4"),
        "use_clone": get_env_setting("ORYON_SARVAM_USE_CLONE", "true").lower() in ("1", "true", "yes", "on"),
        "clone_voice_ml_ready": bool(vid_ml),
        "clone_voice_en_ready": bool(vid_en),
        "clone_voice_ml_id": vid_ml,
        "clone_voice_en_id": vid_en,
        "cache_wavs": cached,
        "supported_languages_count": len(set(SUPPORTED_LANGUAGES.values())),
        "local_fallback_intact": True,
    }


@dataclass
class SynthResult:
    wav_bytes: bytes
    headers: dict[str, str]


class SarvamClient:
    """Async Sarvam Cloud client with safe error handling and WAV caching."""

    def __init__(self, base_url: str = SARVAM_BASE_URL, timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._http: httpx.AsyncClient | None = None

    def _get_http(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(
                timeout=self.timeout,
                limits=httpx.Limits(max_connections=8, max_keepalive_connections=4),
            )
        return self._http

    def _headers(self) -> dict[str, str]:
        key = get_sarvam_api_key()
        if not key:
            raise RuntimeError("SARVAM_API_KEY is not configured in environment or .env")
        return {"api-subscription-key": key}

    @staticmethod
    def _cache_path(kind: str, text: str, lang_code: str, voice_or_model: str) -> Path:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(f"{kind}|{voice_or_model}|{lang_code}|{text}".encode("utf-8")).hexdigest()[:20]
        return CACHE_DIR / f"{kind}_{digest}.wav"

    async def synthesize_clone(
        self,
        text: str,
        language_code: str = "ml-IN",
        voice_id: str | None = None,
        use_cache: bool = True,
    ) -> SynthResult:
        """Synthesize using Ahmad's saved Sarvam cloned voice (POST /voices/clone, multipart/form-data)."""
        lc = normalize_lang_code(language_code, "ml-IN")
        vid = voice_id or (
            get_env_setting("ORYON_SARVAM_VOICE_ID_ML", "")
            if lc == "ml-IN"
            else get_env_setting("ORYON_SARVAM_VOICE_ID_EN", "")
        )
        if not vid:
            vid = get_env_setting("ORYON_SARVAM_VOICE_ID_ML", "") or get_env_setting("ORYON_SARVAM_VOICE_ID_EN", "")
        if not vid:
            raise RuntimeError("No Sarvam cloned voice_id configured")

        cp = self._cache_path("clone", text, lc, vid)
        if use_cache and cp.exists():
            return SynthResult(
                wav_bytes=cp.read_bytes(),
                headers={"x-engine": "sarvam-clone", "x-cache": "hit", "x-voice-id": vid},
            )

        t0 = time.perf_counter()
        # Live API verified: /voices/clone expects form fields (data=...), not JSON!
        resp = await self._get_http().post(
            f"{self.base_url}/voices/clone",
            headers=self._headers(),
            data={"voice_id": vid, "text": text[:1000], "language_code": lc},
        )
        resp.raise_for_status()
        ct = resp.headers.get("content-type", "")
        if "audio" in ct or resp.content[:4] == b"RIFF":
            wav = resp.content
        else:
            j = resp.json()
            b64 = j.get("audio_b64") or j.get("audio") or ""
            wav = base64.b64decode(b64) if b64 else b""
        if not wav:
            raise RuntimeError("Sarvam /voices/clone returned empty audio")
        if use_cache and len(text) <= 220:
            cp.write_bytes(wav)
        ms = (time.perf_counter() - t0) * 1000.0
        return SynthResult(
            wav_bytes=wav,
            headers={
                "x-engine": "sarvam-clone",
                "x-cache": "miss",
                "x-voice-id": vid,
                "x-latency-ms": f"{ms:.0f}",
            },
        )

    async def synthesize_bulbul(
        self,
        text: str,
        language_code: str = "ml-IN",
        model: str | None = None,
        speaker: str | None = None,
        pace: float = 1.0,
        sample_rate: int = 24000,
        use_cache: bool = True,
    ) -> SynthResult:
        """Synthesize using Sarvam Bulbul TTS (bulbul:v3 / bulbul:v4-flash / bulbul:v4-pro)."""
        lc = normalize_lang_code(language_code, "ml-IN")
        mdl = (model or get_env_setting("ORYON_SARVAM_TTS_MODEL", "bulbul:v3")).strip()
        if mdl == "bulbul:v4":
            mdl = "bulbul:v4-flash"
        spk_map = DEFAULT_BULBUL_SPEAKERS.get(mdl, DEFAULT_BULBUL_SPEAKERS["bulbul:v3"])
        spk = speaker or spk_map.get(lc, spk_map["default"])

        cp = self._cache_path(f"bulbul_{mdl.replace(':', '_')}", text, lc, spk)
        if use_cache and cp.exists():
            return SynthResult(
                wav_bytes=cp.read_bytes(),
                headers={"x-engine": mdl, "x-speaker": spk, "x-cache": "hit"},
            )

        t0 = time.perf_counter()
        resp = await self._get_http().post(
            f"{self.base_url}/text-to-speech",
            headers=self._headers(),
            json={
                "text": text[:2500],
                "language_code": lc,
                "model": mdl,
                "speaker": spk,
                "pace": max(0.5, min(2.0, float(pace))),
                "speech_sample_rate": int(sample_rate),
            },
        )
        resp.raise_for_status()
        j = resp.json()
        auds = j.get("audios") or []
        if not auds:
            raise RuntimeError(f"Sarvam {mdl} returned empty audios list")
        wav = base64.b64decode(auds[0])
        if use_cache and len(text) <= 220:
            cp.write_bytes(wav)
        ms = (time.perf_counter() - t0) * 1000.0
        return SynthResult(
            wav_bytes=wav,
            headers={
                "x-engine": mdl,
                "x-speaker": spk,
                "x-cache": "miss",
                "x-latency-ms": f"{ms:.0f}",
            },
        )

    async def synthesize_preferred(self, text: str, lang: str = "ml", pace: float = 1.0) -> SynthResult:
        """Primary ORYON Sarvam route: Ahmad's cloned voice first (if enabled), then Bulbul fallback."""
        lc = normalize_lang_code(lang, "ml-IN")
        use_clone = get_env_setting("ORYON_SARVAM_USE_CLONE", "true").lower() in ("1", "true", "yes", "on")
        if use_clone:
            try:
                return await self.synthesize_clone(text, language_code=lc)
            except Exception as exc:
                print(f"[SARVAM] Clone fallback to Bulbul ({lc}): {type(exc).__name__}: {exc}", flush=True)
        return await self.synthesize_bulbul(text, language_code=lc, pace=pace)

    async def transcribe_saaras(
        self,
        wav_bytes: bytes,
        language: str = "auto",
        mode: str | None = None,
        model: str | None = None,
    ) -> dict[str, Any]:
        """Transcribe audio via Sarvam Saaras v4 (supports Malayalam, English, and Manglish codemix)."""
        mdl = model or get_env_setting("ORYON_SARVAM_STT_MODEL", "saaras:v4")
        raw_lang = (language or "auto").strip().lower()
        effective_mode = mode or ("codemix" if raw_lang in ("", "auto") else "transcribe")
        data: dict[str, str] = {"model": mdl, "mode": effective_mode}
        if raw_lang not in ("", "auto"):
            data["language_code"] = normalize_lang_code(raw_lang, "ml-IN")

        t0 = time.perf_counter()
        resp = await self._get_http().post(
            f"{self.base_url}/speech-to-text",
            headers=self._headers(),
            data=data,
            files={"file": ("utterance.wav", wav_bytes, "audio/wav")},
        )
        resp.raise_for_status()
        j = resp.json()
        ms = (time.perf_counter() - t0) * 1000.0
        lc = str(j.get("language_code") or "en-IN")
        short_lang = "ml" if lc.lower().startswith("ml") else ("en" if lc.lower().startswith("en") else lc.split("-")[0].lower())
        return {
            "text": str(j.get("transcript") or "").strip(),
            "language": short_lang,
            "language_code": lc,
            "engine": mdl,
            "mode": effective_mode,
            "latency_ms": round(ms, 1),
            "request_id": j.get("request_id", ""),
        }

    async def translate_text(
        self,
        text: str,
        target_lang: str,
        source_lang: str = "auto",
        model: str = "sarvam-translate:v1",
    ) -> dict[str, Any]:
        """Translate text across 11 Indian languages + English using Sarvam Translate / Mayura."""
        tgt = normalize_lang_code(target_lang, "ml-IN")
        src = "auto" if (source_lang or "").strip().lower() in ("", "auto") else normalize_lang_code(source_lang, "en-IN")
        payload: dict[str, Any] = {
            "input": text[:2000],
            "source_language_code": src,
            "target_language_code": tgt,
            "model": model,
        }
        t0 = time.perf_counter()
        resp = await self._get_http().post(f"{self.base_url}/translate", headers=self._headers(), json=payload)
        resp.raise_for_status()
        j = resp.json()
        return {
            "ok": True,
            "translated_text": j.get("translated_text", ""),
            "source_language_code": j.get("source_language_code", src),
            "target_language_code": tgt,
            "model": model,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
        }

    async def detect_language(self, text: str) -> dict[str, Any]:
        """Detect language & script code via Sarvam /text-lid."""
        resp = await self._get_http().post(
            f"{self.base_url}/text-lid",
            headers=self._headers(),
            json={"input": text[:1000]},
        )
        resp.raise_for_status()
        j = resp.json()
        return {
            "ok": True,
            "language_code": j.get("language_code", ""),
            "script_code": j.get("script_code", ""),
            "request_id": j.get("request_id", ""),
        }

    async def list_voices(self) -> dict[str, Any]:
        resp = await self._get_http().get(f"{self.base_url}/voices", headers=self._headers())
        resp.raise_for_status()
        return resp.json()

    async def chat_sarvam(
        self,
        messages: list[dict[str, str]],
        model: str = "sarvam-105b-conversations",
        max_tokens: int = 200,
    ) -> str:
        resp = await self._get_http().post(
            f"{self.base_url}/v1/chat/completions",
            headers=self._headers(),
            json={"model": model, "messages": messages, "max_tokens": max_tokens},
        )
        resp.raise_for_status()
        j = resp.json()
        return str(j["choices"][0]["message"]["content"] or "").strip()

    async def run_roundtrip_eval(self, phrases: list[tuple[str, str]] | None = None) -> dict[str, Any]:
        """Beta Testers QA Harness: TTS -> Saaras v4 STT round-trip scoring across Clone, Bulbul v4-flash & v3."""
        test_phrases = phrases or [
            ("ml-IN", "നമസ്കാരം അഹ്മദ്! ഓറിയോൺ തയ്യാറാണ്."),
            ("ml-IN", "ഇന്ന് കാലാവസ്ഥ നല്ലതാണ്, നമുക്ക് സ്നോ പീക്കിലേക്ക് പോകാം."),
            ("en-IN", "Hello Ahmad, all systems are online and ready in the 3D world."),
            ("ml-IN", "ഓക്കേ, YouTube trailer ഇപ്പോൾ play ചെയ്യാം."),
        ]
        results: list[dict[str, Any]] = []
        engines = [
            ("clone", None),
            ("bulbul:v4-flash", "shubh_enhi_ads"),
            ("bulbul:v3", "gokul"),
        ]
        for eng, spk in engines:
            for lc, text in test_phrases:
                entry: dict[str, Any] = {"engine": eng, "language_code": lc, "input": text}
                try:
                    t0 = time.perf_counter()
                    if eng == "clone":
                        sr_res = await self.synthesize_clone(text, language_code=lc, use_cache=False)
                    else:
                        sr_res = await self.synthesize_bulbul(text, language_code=lc, model=eng, speaker=spk if lc == "ml-IN" else None, use_cache=False)
                    tts_ms = (time.perf_counter() - t0) * 1000.0
                    arr, sr = sf.read(io.BytesIO(sr_res.wav_bytes))
                    dur_s = len(arr) / float(sr) if sr else 0.0
                    mode = "codemix" if any(ord(ch) < 128 and ch.isalpha() for ch in text) and any(0x0D00 <= ord(ch) <= 0x0D7F for ch in text) else "transcribe"
                    stt = await self.transcribe_saaras(sr_res.wav_bytes, language=lc, mode=mode)
                    sim = SequenceMatcher(None, text.lower().strip(), stt["text"].lower().strip()).ratio()
                    entry.update({
                        "ok": True,
                        "tts_ms": round(tts_ms, 1),
                        "audio_dur_s": round(dur_s, 2),
                        "rtf": round((tts_ms / 1000.0) / max(0.01, dur_s), 3),
                        "stt_ms": stt["latency_ms"],
                        "roundtrip_text": stt["text"],
                        "char_similarity": round(sim, 3),
                        "mode": mode,
                    })
                except Exception as exc:
                    entry.update({"ok": False, "error": f"{type(exc).__name__}: {exc}"})
                results.append(entry)

        report = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "results": results,
            "summary_by_engine": {},
        }
        for eng, _ in engines:
            rows = [r for r in results if r["engine"] == eng and r.get("ok")]
            if rows:
                report["summary_by_engine"][eng] = {
                    "count": len(rows),
                    "avg_tts_ms": round(sum(r["tts_ms"] for r in rows) / len(rows), 1),
                    "avg_stt_ms": round(sum(r["stt_ms"] for r in rows) / len(rows), 1),
                    "avg_similarity": round(sum(r["char_similarity"] for r in rows) / len(rows), 3),
                    "avg_rtf": round(sum(r["rtf"] for r in rows) / len(rows), 3),
                }
        EVAL_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        EVAL_REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report


_SHARED_CLIENT: SarvamClient | None = None


def get_sarvam_client() -> SarvamClient:
    global _SHARED_CLIENT
    if _SHARED_CLIENT is None:
        _SHARED_CLIENT = SarvamClient()
    return _SHARED_CLIENT
