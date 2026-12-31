"""Tests for Ahmad owner identity, creator rule, and owner-only voiceprint gate."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from audio.speaker_verify import enroll_acoustic_voiceprint, score_acoustic_similarity  # noqa: E402
from core.app import app
from core.auth import get_session_token  # noqa: E402
from core.memory import OryonMemory  # noqa: E402
from llm.client import build_system_prompt  # noqa: E402


def _synth_voice_tone(f0: float, sr: int = 16000, dur: float = 2.0) -> np.ndarray:
    t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    sig = np.zeros_like(t)
    for k in range(1, 14):
        amp = 1.0 / (k ** 1.35)
        sig += amp * np.sin(2.0 * np.pi * (f0 * k) * t)
    sig /= max(float(np.max(np.abs(sig))), 1e-6)
    return (sig * 0.4).astype(np.float32)


def test_creator_identity_en_and_ml(tmp_path: Path) -> None:
    mem = OryonMemory(str(tmp_path / "m.db"))
    sys_prompt = build_system_prompt(mem)
    assert "Ahmad" in sys_prompt

    with TestClient(app, base_url="http://127.0.0.1:8765", headers={"X-Oryon-Token": get_session_token()}) as client:
        r_en = client.post("/api/chat", json={"text": "Who made you?", "speak": False})
        assert r_en.status_code == 200
        assert "Ahmad" in r_en.json()["text"]

        r_ml = client.post("/api/chat", json={"text": "ആരാണ് നിന്നെ ഉണ്ടാക്കിയത്?", "speak": False})
        assert r_ml.status_code == 200
        assert "അഹ്മദ്" in r_ml.json()["text"]


def test_acoustic_voiceprint_distinguishes_owner_from_other_voice(tmp_path: Path) -> None:
    wav_owner_1 = tmp_path / "owner_1.wav"
    wav_owner_2 = tmp_path / "owner_2.wav"
    print_npz = tmp_path / "print.npz"

    sf.write(str(wav_owner_1), _synth_voice_tone(118.0), 16000)
    sf.write(str(wav_owner_2), _synth_voice_tone(122.0), 16000)
    info = enroll_acoustic_voiceprint([wav_owner_1, wav_owner_2], out_path=print_npz)
    assert info["samples"] == 2

    owner_score = score_acoustic_similarity(_synth_voice_tone(120.0), sr=16000, print_path=print_npz)
    other_score = score_acoustic_similarity(_synth_voice_tone(275.0), sr=16000, print_path=print_npz)
    assert owner_score > other_score
    assert owner_score >= 0.90


def test_owner_lock_endpoint() -> None:
    with TestClient(app, base_url="http://127.0.0.1:8765", headers={"X-Oryon-Token": get_session_token()}) as client:
        cur = client.get("/api/voice/owner-lock").json()
        assert "owner_only_voice" in cur
        orig = cur["owner_only_voice"]
        toggled = client.post("/api/voice/owner-lock", json={"enabled": orig}).json()
        assert toggled["owner_only_voice"] == orig


def test_raw_tool_echo_is_replaced_with_spoken_reply() -> None:
    from unittest.mock import patch

    async def fake_stream(*_args, **_kwargs):
        yield {"event": "token", "text": 'neural_command(action="open")'}
        yield {"event": "done", "text": 'neural_command(action="open")'}

    with TestClient(app, base_url="http://127.0.0.1:8765", headers={"X-Oryon-Token": get_session_token()}) as client:
        with patch("core.app.runtime.llm.stream_turn", side_effect=fake_stream):
            res = client.post("/api/chat", json={"text": "open the neural lab", "speak": False})
            assert res.status_code == 200
            txt = res.json()["text"]
            assert "neural_command(" not in txt
            assert "Ahmad" in txt
