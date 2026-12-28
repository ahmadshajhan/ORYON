"""Voice & HUD tools exposing Sarvam Cloud AI capabilities inside ORYON."""

from __future__ import annotations

from typing import Any

from tools.registry import TIER_READ_ONLY, TIER_REVERSIBLE, ToolRegistry
from tts.sarvam_client import get_sarvam_client, get_sarvam_status, update_runtime_mode


def register_sarvam_tools(registry: ToolRegistry) -> None:
    """Register Sarvam Translate, Language ID, Voice List & live Provider Switch tools."""

    @registry.register("sarvam_translate", tier=TIER_READ_ONLY)
    async def sarvam_translate(text: str, target_lang: str = "ml-IN", source_lang: str = "auto") -> dict[str, Any]:
        """Translate text between English and 11 Indian languages (ml, hi, ta, te, kn, bn, mr, gu, pa, od) via Sarvam Translate."""
        if not text.strip():
            return {"ok": False, "error": "Empty text"}
        try:
            return await get_sarvam_client().translate_text(text, target_lang=target_lang, source_lang=source_lang)
        except Exception as exc:
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    @registry.register("sarvam_detect_language", tier=TIER_READ_ONLY)
    async def sarvam_detect_language(text: str) -> dict[str, Any]:
        """Detect language and script code of a phrase using Sarvam /text-lid."""
        if not text.strip():
            return {"ok": False, "error": "Empty text"}
        try:
            return await get_sarvam_client().detect_language(text)
        except Exception as exc:
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    @registry.register("sarvam_list_voices", tier=TIER_READ_ONLY)
    async def sarvam_list_voices() -> dict[str, Any]:
        """List saved cloned voices on Sarvam Cloud and show current ORYON voice provider status."""
        status = get_sarvam_status()
        try:
            data = await get_sarvam_client().list_voices()
            return {"ok": True, "status": status, "voices": data.get("data", {}).get("voices", [])}
        except Exception as exc:
            return {"ok": False, "status": status, "error": f"{type(exc).__name__}: {exc}"}

    @registry.register("sarvam_voice_mode", tier=TIER_REVERSIBLE)
    async def sarvam_voice_mode(
        tts_provider: str = "",
        stt_provider: str = "",
        tts_model: str = "",
        use_clone: bool = True,
    ) -> dict[str, Any]:
        """Switch ORYON live between Sarvam Cloud (clone / bulbul:v3 / bulbul:v4-flash) and untouched local offline engines."""
        st = update_runtime_mode(
            tts_provider=tts_provider or None,
            stt_provider=stt_provider or None,
            tts_model=tts_model or None,
            use_clone=use_clone,
        )
        return {"ok": True, **st}
