"""Tests for Phase 4 data-driven highway gate relay registry & world sheets."""

from __future__ import annotations

import pathlib
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from core.world_relays import WorldRelayRegistry


def test_relay_progression_and_persistence(tmp_path: pathlib.Path) -> None:
    state_file = tmp_path / "relay_state.json"
    reg = WorldRelayRegistry(state_path=state_file)

    # Initial state: Home restored -> Puranadu reachable, Camping locked
    assert reg.is_relay_restored("home_hub") is True
    assert reg.can_travel_to("Earth_Puranadu") is True
    assert reg.can_travel_to("Earth_Camping") is False

    # Cannot skip directly to Camping relay before restoring Puranadu
    with pytest.raises(ValueError, match="puranadu_barn"):
        reg.restore_relay("camping_ridge", choice="quiet_shield_first")

    # Invalid branch choice rejected
    with pytest.raises(ValueError, match="Invalid choice"):
        reg.restore_relay("puranadu_barn", choice="made_up_branch")

    # Restore Puranadu with kuttan_first choice -> unlocks Camping & Meadow
    out = reg.restore_relay(
        "puranadu_barn",
        choice="kuttan_first",
        note="Harvest saved before storm.",
    )
    assert out["ok"] is True
    assert "Earth_Camping" in out["unlocked_gates"]
    assert reg.can_travel_to("Earth_Camping") is True

    # Reload from disk -> choice & unlock survive restart!
    reloaded = WorldRelayRegistry(state_path=state_file)
    assert reloaded.is_relay_restored("puranadu_barn") is True
    ctx = reloaded.carry_forward_context("Earth_Puranadu")
    assert ctx["choice"] == "kuttan_first"
    assert "Harvest saved before storm." in ctx["notes"]

    # Restore Camping with quiet_shield_first -> unlocks MotelRoad
    out2 = reloaded.restore_relay("camping_ridge", choice="quiet_shield_first")
    assert "Earth_MotelRoad" in out2["unlocked_gates"]
    assert reloaded.can_travel_to("Earth_MotelRoad") is True


def test_world_sheets_exist_for_first_three_connected_worlds() -> None:
    for name in ("home.md", "puranadu.md", "camping.md"):
        p = REPO_ROOT / "worlds" / name
        assert p.exists(), f"Missing world sheet {p}"
        txt = p.read_text(encoding="utf-8")
        # Must cover all 6 oryon-world-story sections
        for marker in ("## 1.", "## 2.", "## 3.", "## 4.", "## 5.", "## 6."):
            assert marker in txt, f"{name} missing section {marker}"
