"""Tests for Phase 5 per-character tool allow-lists."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.character_policy import (
    ASSISTANT_EXTRA_TOOLS,
    GAME_SAFE_TOOLS,
    allowed_tools_for,
    check_tool_permission,
)


def test_npcs_restricted_to_game_tools_only() -> None:
    npcs = [
        "puranadu_farmer", "leela", "bridge_engineer", "robot", "george",
        "kai", "maya", "nyx", "titan", "shadow", "sage", "nova", "unknown_npc",
    ]
    for npc in npcs:
        allowed = allowed_tools_for(npc)
        assert allowed == GAME_SAFE_TOOLS, f"{npc} got unexpected tools: {allowed - GAME_SAFE_TOOLS}"
        for dangerous in ("mail_send", "mail_draft", "run_shell", "search_files", "open_app", "screen_record"):
            dec = check_tool_permission(npc, dangerous)
            assert dec.allowed is False, f"NPC {npc} must be blocked from {dangerous}"
            assert "denied" in dec.reason
        for safe in ("move_to", "update_quest", "recall_memory", "play_gesture"):
            dec = check_tool_permission(npc, safe)
            assert dec.allowed is True
            assert dec.requires_confirmation is False


def test_assistant_and_hero_require_confirmation_on_sensitive_tools() -> None:
    for priv in ("oryon", "assistant", "hero"):
        assert ASSISTANT_EXTRA_TOOLS <= allowed_tools_for(priv)
        for sensitive in ("mail_send", "run_shell", "screen_record"):
            dec = check_tool_permission(priv, sensitive)
            assert dec.allowed is True
            assert dec.requires_confirmation is True
        dec_safe = check_tool_permission(priv, "tell_time")
        assert dec_safe.allowed is True
        assert dec_safe.requires_confirmation is False


def test_unknown_tool_denied_for_everyone() -> None:
    for aid in ("oryon", "hero", "leela", "puranadu_farmer"):
        dec = check_tool_permission(aid, "delete_system_drive")
        assert dec.allowed is False


def test_voice_command_enforces_character_allowlist_and_confirmation(monkeypatch) -> None:
    from fastapi.testclient import TestClient
    from core.app import app
    from core.auth import get_session_token

    monkeypatch.setenv("ORYON_AUTOMATION_DRY_RUN", "1")
    headers = {"X-Oryon-Token": get_session_token()}
    with TestClient(app, base_url="http://127.0.0.1:8765", headers=headers) as client:
        # NPCs cannot execute desktop/browser/download/wallpaper tools
        for npc in ("leela", "robot", "puranadu_farmer", "sage", "titan"):
            r = client.post(
                "/api/agents/voice_command",
                json={"agent_id": npc, "text": "download wallpaper of aurora", "synthesize": False},
            )
            assert r.status_code == 403, f"{npc} expected 403, got {r.status_code}: {r.text}"
            body = r.json()
            assert body["ok"] is False and body["kind"] == "tool_denied"

        # Privileged assistant can invoke non-sensitive automation (dry run)
        r_ok = client.post(
            "/api/agents/voice_command",
            json={"agent_id": "oryon", "text": "next video", "synthesize": False},
        )
        assert r_ok.status_code == 200 and r_ok.json()["ok"] is True

        # Privileged assistant still needs explicit confirmation for sensitive screen_record
        from core.app import runtime
        r_conf = client.post(
            "/api/agents/voice_command",
            json={"agent_id": "hero", "text": "start screen recording", "synthesize": False},
        )
        assert r_conf.status_code == 409, f"expected 409, got {r_conf.status_code}: {r_conf.text}"
        cid = r_conf.json()["confirmation_id"]
        try:
            assert r_conf.json()["kind"] == "confirmation_required"
            assert cid
        finally:
            runtime.state.pending_confirmations.pop(cid, None)
