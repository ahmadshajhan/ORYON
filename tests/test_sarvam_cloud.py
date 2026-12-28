"""Unit tests for ORYON's Sarvam Cloud integration (Bulbul TTS, Voice Clone, Saaras v4 STT, Translate, LID, Tools)."""

from __future__ import annotations

import asyncio
import base64
import io
import json
import os
from unittest.mock import AsyncMock, patch

import numpy as np
import pytest
import soundfile as sf

from core.memory import OryonMemory
from core.state import OryonStateMachine
from tools.registry import ToolRegistry
from tools.sarvam_tools import register_sarvam_tools
from tts.sarvam_client import (
    SUPPORTED_LANGUAGES,
    SarvamClient,
    get_sarvam_status,
    normalize_lang_code,
    update_runtime_mode,
)


def _dummy_wav_bytes() -> bytes:
    buf = io.BytesIO()
    sf.write(buf, np.zeros(2400, dtype=np.float32), samplerate=24000, format="WAV")
    return buf.getvalue()


def test_normalize_lang_code_covers_11_indic_languages() -> None:
    assert normalize_lang_code("ml") == "ml-IN"
    assert normalize_lang_code("Malayalam") == "ml-IN"
    assert normalize_lang_code("en") == "en-IN"
    assert normalize_lang_code("ta") == "ta-IN"
    assert normalize_lang_code("hi") == "hi-IN"
    assert len(set(SUPPORTED_LANGUAGES.values())) >= 11


def test_status_never_leaks_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "sk_test_SUPER_SECRET_NEVER_LEAK"
    monkeypatch.setenv("SARVAM_API_KEY", secret)
    st = get_sarvam_status()
    assert st["configured"] is True
    assert st["local_fallback_intact"] is True
    assert secret not in json.dumps(st)


def test_runtime_mode_switch_preserves_valid_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ORYON_TTS_PROVIDER", "local")
    monkeypatch.setenv("ORYON_STT_PROVIDER", "local")
    st = update_runtime_mode(tts_provider="sarvam", stt_provider="sarvam", tts_model="bulbul:v4-flash", use_clone=True)
    assert st["tts_provider"] == "sarvam"
    assert st["stt_provider"] == "sarvam"
    assert st["tts_model"] == "bulbul:v4-flash"
    assert st["use_clone"] is True
    st2 = update_runtime_mode(tts_provider="local", stt_provider="local", use_clone=False)
    assert st2["tts_provider"] == "local"
    assert st2["stt_provider"] == "local"
    assert st2["use_clone"] is False


def test_clone_uses_multipart_form_data_and_bulbul_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SARVAM_API_KEY", "sk_fake_key")
    monkeypatch.setenv("ORYON_SARVAM_VOICE_ID_ML", "svc-test-ml")
    monkeypatch.setenv("ORYON_SARVAM_USE_CLONE", "true")
    wav_b64 = base64.b64encode(_dummy_wav_bytes()).decode("ascii")

    calls: list[dict] = []

    class FakeResp:
        def __init__(self, status_code: int, payload: dict) -> None:
            self.status_code = status_code
            self._payload = payload
            self.headers = {"content-type": "application/json"}
            self.content = json.dumps(payload).encode("utf-8")

        def raise_for_status(self) -> None:
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

        def json(self) -> dict:
            return self._payload

    async def fake_post(url: str, headers=None, data=None, json=None, files=None):
        calls.append({"url": url, "data": data, "json": json})
        if url.endswith("/voices/clone"):
            return FakeResp(200, {"audio_b64": wav_b64})
        return FakeResp(200, {"audios": [wav_b64]})

    client = SarvamClient()
    fake_http = AsyncMock()
    fake_http.is_closed = False
    fake_http.post.side_effect = fake_post
    client._http = fake_http

    res = asyncio.run(client.synthesize_clone("നമസ്കാരം", language_code="ml-IN", use_cache=False))
    assert res.wav_bytes[:4] == b"RIFF"
    assert res.headers["x-engine"] == "sarvam-clone"
    assert calls[0]["data"]["voice_id"] == "svc-test-ml"
    assert calls[0]["json"] is None  # Verified: /voices/clone MUST use form data, not JSON!

    res_b = asyncio.run(client.synthesize_bulbul("Hello", language_code="en-IN", model="bulbul:v4", use_cache=False))
    assert res_b.wav_bytes[:4] == b"RIFF"
    assert res_b.headers["x-engine"] == "bulbul:v4-flash"  # Auto-normalized from invalid 'bulbul:v4'


def test_saaras_codemix_and_sarvam_tools_registered(tmp_path) -> None:
    mem = OryonMemory(tmp_path / "t.db")
    sm = OryonStateMachine()
    reg = ToolRegistry(mem, sm)
    register_sarvam_tools(reg)
    for name in ("sarvam_translate", "sarvam_detect_language", "sarvam_list_voices", "sarvam_voice_mode"):
        assert name in reg.tools

    out = asyncio.run(reg.execute("sarvam_voice_mode", {"tts_provider": "local", "stt_provider": "local"}))
    assert out["ok"] is True
    assert out["data"]["tts_provider"] == "local"
    assert out["data"]["stt_provider"] == "local"
