"""Tests for C++ snow world engine, internet speed alerts, foreground app targets, and themes."""

from __future__ import annotations

import asyncio
from unittest.mock import patch

from core.alerts import ProactiveAlertEngine
from core.config import load_config
from core.memory import OryonMemory
from core.state import AssistantState, OryonStateMachine
from core.world_engine import WorldEngineBridge
from tools.windows_apps import resolve_app_target


def test_cpp_world_engine_native_simulation() -> None:
    eng = WorldEngineBridge(snow_count=120)
    assert eng.backend == "cpp_native"
    snow = eng.get_snow_sample(50)
    assert len(snow) == 50
    st_silent = eng.step(dt=0.02, audio_level=0.0, is_speaking=False, altitude=0.0)
    st_speak = eng.step(dt=0.02, audio_level=0.75, is_speaking=True, altitude=0.0)
    assert st_speak["mouth_open"] > st_silent["mouth_open"]

    yt = eng.set_portal("youtube")
    assert yt["ok"] is True
    sp = eng.set_portal("space")
    assert sp["ok"] is True
    assert sp["mode"] == 4


def test_builtin_gmail_youtube_whatsapp_resolution(tmp_path) -> None:
    mem = OryonMemory(tmp_path / "app_test.db")
    assert "mail.google.com" in resolve_app_target("gmail", mem)["target"]
    assert "youtube.com" in resolve_app_target("youtube", mem)["target"]
    assert "whatsapp" in resolve_app_target("whatsapp", mem)["target"]


def test_proactive_network_speed_and_malayalam_alerts(tmp_path) -> None:
    async def _run() -> None:
        mem = OryonMemory(tmp_path / "alert_test.db")
        st = OryonStateMachine()
        st.language_override = "ml"
        spoken: list[str] = []

        async def _fake_speak(text: str) -> None:
            spoken.append(text)

        engine = ProactiveAlertEngine(mem, st, speak_fn=_fake_speak)
        engine._tick_count = 1  # Next tick hits 2 (probe tick)

        with patch("core.alerts.measure_network_speed_sync", return_value={"online": True, "ping_ms": 220.0, "speed_mbps": 0.4}):
            await engine._tick()
        assert any("ഇന്റർനെറ്റ് വേഗത കുറവാണ്" in s for s in spoken)

        spoken.clear()
        engine._tick_count = 17  # Next tick hits 18 (interval_ticks)
        with patch("core.alerts.measure_network_speed_sync", return_value={"online": False, "ping_ms": None, "speed_mbps": 0.0}):
            await engine._tick()
        assert any("ഇന്റർനെറ്റ് കണക്ഷൻ നഷ്ടപ്പെട്ടു" in s for s in spoken)

    asyncio.run(_run())


def test_config_defaults_obsidian_and_hands_free() -> None:
    cfg = load_config()
    assert cfg["hud"]["default_theme"] == "POLAR_NIGHT"
    assert cfg["audio"]["hands_free_vad_wake"] is True
    assert cfg["audio"]["always_listen_owner"] is True
    assert cfg["alerts"]["net_check_enabled"] is True
