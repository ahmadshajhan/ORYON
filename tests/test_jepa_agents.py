"""Tests for ORYON JEPA-inspired Multi-Agent World Model & Bilingual Unity Voice Hub."""

from pathlib import Path
from core.jepa_world import JepaWorldModel, ACTIONS
from core.agent_hub import parse_unity_voice_command, detect_ml_or_en


def test_jepa_online_learning_reduces_error(tmp_path: Path):
    jm = JepaWorldModel(state_path=tmp_path / "jepa.json", seed=7, lr=0.06)
    first = jm.step_agent("robot", weather="clear", player_near=False)
    assert first["action"] in ACTIONS
    losses = [jm.step_agent("robot", weather="clear", player_near=False)["jepa_loss"] for _ in range(30)]
    assert losses[-1] <= losses[0] + 0.05


def test_jepa_civilization_step_all_and_persistence(tmp_path: Path):
    sp = tmp_path / "jepa.json"
    jm = JepaWorldModel(state_path=sp, seed=11)
    out = jm.step_all(active_world="Earth_CobaltCity", weather="rain", persist=True)
    assert out["ok"] is True
    assert out["agent_count"] == 14
    assert sp.exists()
    jm2 = JepaWorldModel(state_path=sp, seed=11)
    assert jm2.step_count == 1
    assert jm2.find_agent("officer_stan") is not None
    assert jm2.find_agent("റാക്കൂൺ").agent_id == "raccoon"


def test_jepa_agent_threat_flee_and_hunger_graze(tmp_path: Path):
    jm = JepaWorldModel(state_path=tmp_path / "jepa.json")
    r_flee = jm.step_agent("rabbit", threat_level=0.95)
    assert r_flee["action"] == "flee_threat"
    jm.agents["rabbit"].threat = 0.0
    jm.agents["rabbit"].hunger = 0.90
    r_graze = jm.step_agent("rabbit")
    assert r_graze["action"] == "graze_forage"


def test_unity_bilingual_voice_commands():
    assert parse_unity_voice_command("walk forward")["action"] == "walk"
    assert parse_unity_voice_command("നടക്ക്")["action"] == "walk"
    assert parse_unity_voice_command("run fast")["action"] == "run"
    assert parse_unity_voice_command("stop")["action"] == "stop"
    assert parse_unity_voice_command("drive herbie beetle")["action"] == "drive_vehicle"
    assert parse_unity_voice_command("board cobalt ocean station")["action"] == "board_cobalt"
    assert parse_unity_voice_command("go to snow peak")["scene"] == "Earth_SnowPeak"
    assert parse_unity_voice_command("പുറനാട് പോ")["scene"] == "Earth_Puranadu"
    assert parse_unity_voice_command("next world")["action"] == "next_world"
    assert parse_unity_voice_command("talk to george")["agent_id"] == "george"
    assert detect_ml_or_en("ഹലോ റാക്കൂൺ") == "ml-IN"
    assert detect_ml_or_en("hello robot") == "en-IN"
