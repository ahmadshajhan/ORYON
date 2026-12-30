"""Tests for Phase 13 Windows Power Actions & Unified System Automation Routing."""

from __future__ import annotations

import os
from fastapi.testclient import TestClient

from core.agent_hub import parse_system_automation_command
from core.app import app
from core.auth import get_session_token
from tools.power_actions import _fetch_wikimedia_image

client = TestClient(app, base_url="http://127.0.0.1:8765", headers={"X-Oryon-Token": get_session_token()})


def test_parse_all_requested_en_and_ml_automations():
    assert parse_system_automation_command("play next video")["tool"] == "youtube_in_tab"
    assert parse_system_automation_command("അടുത്ത വീഡിയോ")["args"]["action"] == "next"
    assert parse_system_automation_command("pause video")["args"]["action"] == "pause"
    assert parse_system_automation_command("open whatsapp")["tool"] == "whatsapp_open"
    assert parse_system_automation_command("വാട്സാപ്പ് തുറക്ക്")["tool"] == "whatsapp_open"
    assert parse_system_automation_command("open youtube")["tool"] == "youtube_search_play"
    assert parse_system_automation_command("search google for Kerala tourism")["tool"] == "google_search"
    assert parse_system_automation_command("ഗൂഗിളിൽ സെർച്ച് AI")["tool"] == "google_search"
    assert parse_system_automation_command("ask chatgpt about quantum computing")["tool"] == "chatgpt_ask"
    assert parse_system_automation_command("ചാറ്റ് ജിപിടിയിൽ സെർച്ച് JEPA")["tool"] == "chatgpt_ask"
    assert parse_system_automation_command("download wallpaper of mountains and set it")["tool"] == "download_wallpaper"
    assert parse_system_automation_command("പുതിയ വാൾപേപ്പർ ഡൗൺലോഡ് ചെയ്ത് ഇട്")["tool"] == "download_wallpaper"
    assert parse_system_automation_command("download image of sunset ocean")["tool"] == "download_image"
    assert parse_system_automation_command("download video https://youtu.be/dQw4w9WgXcQ")["tool"] == "download_video"
    assert parse_system_automation_command("switch to dark mode")["args"]["setting"] == "dark_mode"
    assert parse_system_automation_command("open display settings")["args"]["setting"] == "display"
    assert parse_system_automation_command("volume up")["args"]["action"] == "volume_up"


def test_voice_command_executes_system_actions_dry_run(monkeypatch):
    monkeypatch.setenv("ORYON_AUTOMATION_DRY_RUN", "1")
    for text, expected_tool in [
        ("next video", "youtube_in_tab"),
        ("search google for Sarvam AI", "google_search"),
        ("ask chatgpt about black holes", "chatgpt_ask"),
        ("download wallpaper of aurora", "download_wallpaper"),
        ("download video lofi beats", "download_video"),
        ("dark mode", "system_setting"),
    ]:
        r = client.post("/api/agents/voice_command", json={"text": text, "synthesize": False})
        assert r.status_code == 200, f"{text}: {r.text}"
        j = r.json()
        assert j["ok"] is True and j["kind"] == "system_action" and j["tool"] == expected_tool, f"{text}: {j}"


def test_live_wikimedia_hd_image_download():
    """Verify real HD JPEG image downloads cleanly from Wikimedia Commons (no CAPTCHA/bot bypass)."""
    jpg_bytes, title, src_url = _fetch_wikimedia_image("mountain sunset landscape", min_width=800)
    assert len(jpg_bytes) > 15_000
    assert jpg_bytes[:2] == b"\xff\xd8"  # valid JPEG header
    assert src_url.startswith("http")
    print(f"\n[LIVE-DL] Wikimedia HD image OK: {title} | {len(jpg_bytes)} bytes")
