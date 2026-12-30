"""FastAPI Orchestrator & End-to-End Tool/Math/Memory API tests."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from core.app import app
from core.auth import get_session_token


def test_api_health_and_state() -> None:
    auth_headers = {"X-Oryon-Token": get_session_token()}
    with TestClient(app, base_url="http://127.0.0.1:8765", headers=auth_headers) as client:
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["assistant"] == "ORYON"

        st = client.get("/api/state")
        assert st.status_code == 200
        body = st.json()
        assert "telemetry" in body
        assert "battery" in body["telemetry"]

        files = client.get("/api/files?q=config")
        assert files.status_code == 200
        assert any("config.yaml" in f["name"] for f in files.json())

        hm = client.get("/api/harness/memory")
        assert hm.status_code == 200
        assert "draft_memory" in hm.json()

        # P17 optional extras: audit timeline, quick notes, health doctor summary, digest
        aud = client.get("/api/audit/today")
        assert aud.status_code == 200
        assert aud.json()["enabled"] is True

        note_res = client.post("/api/notes/quick", json={"text": "Review robotics lab report"})
        assert note_res.status_code == 200
        assert client.get("/api/notes/quick").status_code == 200

        doc = client.get("/api/health/doctor")
        assert doc.status_code == 200
        assert doc.json()["ok"] is True

        dig = client.post("/api/digest/morning")
        assert dig.status_code == 200
        assert dig.json()["ok"] is True


if __name__ == "__main__":
    test_api_health_and_state()
    print("PASS: Core FastAPI API & Telemetry endpoints verified.")
