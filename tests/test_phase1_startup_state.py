"""Phase 1 unit & black-box tests: explicit states, startup diagnostics, dGPU pin, and error recovery."""

from __future__ import annotations

import asyncio
from pathlib import Path
from fastapi.testclient import TestClient

from core.app import app, runtime
from core.auth import get_session_token
from core.state import AssistantState, OryonStateMachine


def _client() -> TestClient:
    return TestClient(app, base_url="http://127.0.0.1:8765", headers={"X-Oryon-Token": get_session_token()})


def test_state_machine_has_all_required_phase1_states() -> None:
    names = {s.value for s in AssistantState}
    for req in ("LOADING", "SLEEP", "LISTENING", "THINKING", "DOING", "SPEAKING", "FOLLOW_UP", "ERROR"):
        assert req in names, f"Missing AssistantState.{req}"

    sm = OryonStateMachine()
    assert sm.state == AssistantState.LOADING
    events: list[dict] = []

    async def _cap(ev: dict) -> None:
        events.append(ev)

    sm.subscribe(_cap)
    asyncio.run(sm.set_state(AssistantState.DOING, reason="unit_test", detail="Opening VS Code"))
    assert sm.state == AssistantState.DOING
    assert sm.status_detail == "Opening VS Code"
    assert events[-1]["state"] == "DOING"
    assert events[-1]["detail"] == "Opening VS Code"

    asyncio.run(sm.set_state(AssistantState.ERROR, reason="unit_err", detail="Ollama server offline"))
    assert sm.state == AssistantState.ERROR
    assert "offline" in sm.status_detail.lower()


def test_api_state_and_health_doctor_plain_english() -> None:
    c = _client()
    st = c.get("/api/state")
    assert st.status_code == 200
    assert "status_detail" in st.json()

    doc = c.get("/api/health/doctor")
    assert doc.status_code == 200
    body = doc.json()
    for key in ("ok", "state", "status_detail", "ready_to_listen", "gpu_preference_pinned", "services", "errors", "ram_free_gb"):
        assert key in body, f"Missing doctor field: {key}"
    assert isinstance(body["services"], list) and len(body["services"]) >= 3
    assert isinstance(body["errors"], list)


def test_llm_crash_sets_error_then_recovers_never_stuck_thinking() -> None:
    c = _client()
    seen_states: list[str] = []
    orig_bc = runtime.state.broadcast
    orig_stream = runtime.llm.stream_turn

    async def spy_bc(etype: str, payload: dict) -> None:
        if etype == "state":
            seen_states.append(str(payload.get("state")))
        return await orig_bc(etype, payload)

    async def broken_stream(*_a, **_kw):
        raise RuntimeError("Simulated crash")
        yield {}

    runtime.state.broadcast = spy_bc
    runtime.llm.stream_turn = broken_stream
    try:
        r = c.post("/api/chat", json={"text": "trigger simulated crash", "speak": False})
        assert r.status_code == 200
        assert "ERROR" in seen_states, f"Expected ERROR state transition, got {seen_states}"
        assert runtime.state.state != AssistantState.THINKING
        assert runtime.state.state == AssistantState.FOLLOW_UP
    finally:
        runtime.state.broadcast = orig_bc
        runtime.llm.stream_turn = orig_stream


def test_edge_dgpu_registry_pin_and_bugs_md() -> None:
    import sys
    if sys.platform == "win32":
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\DirectX\UserGpuPreferences") as k:
            val, _ = winreg.QueryValueEx(k, r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
            assert "GpuPreference=2" in str(val)
    bugs = Path(__file__).resolve().parents[1] / "BUGS.md"
    assert bugs.exists()
    txt = bugs.read_text(encoding="utf-8")
    assert "B-01" in txt and "B-22" in txt
