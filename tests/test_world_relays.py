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


def test_world_sheets_exist_for_all_16_connected_worlds() -> None:
    expected_sheets = (
        "home.md",
        "puranadu.md",
        "camping.md",
        "meadow.md",
        "motelroad.md",
        "snowpeak.md",
        "cobaltcity.md",
        "lasttide.md",
        "bridgebay.md",
        "fantasticcity.md",
        "abandonedcity.md",
        "fantasyvillage.md",
        "space_solarsystem.md",
        "space_orbitstation.md",
        "space_moon.md",
        "space_taris.md",
    )
    for name in expected_sheets:
        p = REPO_ROOT / "worlds" / name
        assert p.exists(), f"Missing world sheet {p}"
        txt = p.read_text(encoding="utf-8")
        # Must cover all 6 oryon-world-story sections
        for marker in ("## 1.", "## 2.", "## 3.", "## 4.", "## 5.", "## 6."):
            assert marker in txt, f"{name} missing section {marker}"

    reg = WorldRelayRegistry()
    assert len(reg.relays) == 16
    for rid, defn in reg.relays.items():
        assert defn.world_sheet, f"Relay {rid} missing world_sheet"
        assert (REPO_ROOT / defn.world_sheet).exists(), f"Relay {rid} world_sheet missing: {defn.world_sheet}"
        assert len(defn.choice_branches) >= 2, f"Relay {rid} needs >= 2 choice_branches"


def test_unity_quest_json_graphs_valid() -> None:
    import json
    quest_dir = REPO_ROOT / "unity_src" / "Assets" / "Resources" / "Quests"
    for fname in (
        "home_first_flicker.json",
        "camping_cedar_echoes.json",
        "meadow_poisoned_pond.json",
        "motel_stranded_travelers.json",
        "snowpeak_blizzard_warning.json",
        "cobalt_port_strike.json",
        "lasttide_shipwreck.json",
        "bridgebay_repair.json",
    ):
        qp = quest_dir / fname
        assert qp.exists(), f"Missing quest JSON {qp}"
        data = json.loads(qp.read_text(encoding="utf-8"))
        states = {s["id"]: s for s in data["states"]}
        init = data["initial_state"]
        assert init in states
        # Every transition target must exist
        for sid, s in states.items():
            for nxt in s.get("allowed_transitions", []):
                assert nxt in states, f"{fname}: state {sid} references missing target {nxt}"
        # Every branch from initial state must reach a terminal state via DFS
        branches = states[init]["allowed_transitions"]
        assert len(branches) >= 2
        for br in branches:
            seen, stack, hit_term = set(), [br], False
            while stack:
                cur = stack.pop()
                if cur in seen:
                    continue
                seen.add(cur)
                if states[cur].get("is_terminal"):
                    hit_term = True
                    continue
                stack.extend(states[cur].get("allowed_transitions", []))
            assert hit_term, f"{fname}: branch {br} cannot reach a terminal ending"


def test_relay_api_endpoints(monkeypatch, tmp_path: pathlib.Path) -> None:
    from fastapi.testclient import TestClient
    import core.world_relays as wr
    from core.app import app
    from core.auth import get_session_token

    monkeypatch.setattr(wr, "DEFAULT_STATE_PATH", tmp_path / "api_relay_state.json")
    headers = {"X-Oryon-Token": get_session_token()}
    with TestClient(app, base_url="http://127.0.0.1:8765", headers=headers) as client:
        r = client.get("/api/worlds/relays")
        assert r.status_code == 200
        body = r.json()
        assert body["ok"] is True
        assert "Earth_Puranadu" in body["unlocked_worlds"]
        assert "Earth_Camping" not in body["unlocked_worlds"]

        # Skipping straight to camping must fail with HTTP 400
        r_skip = client.post("/api/worlds/relays/camping_ridge/restore", json={"choice": "quiet_shield_first"})
        assert r_skip.status_code == 400

        # Restoring puranadu unlocks camping
        r_ok = client.post("/api/worlds/relays/puranadu_barn/restore", json={"choice": "meera_first", "note": "Tarp locked."})
        assert r_ok.status_code == 200
        assert "Earth_Camping" in r_ok.json()["unlocked_gates"]
        r2 = client.get("/api/worlds/relays")
        assert "Earth_Camping" in r2.json()["unlocked_worlds"]
