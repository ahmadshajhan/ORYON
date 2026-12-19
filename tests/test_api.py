"""FastAPI Orchestrator & End-to-End Tool/Math/Memory API tests."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from core.app import app


def test_api_health_and_state() -> None:
    with TestClient(app) as client:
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


if __name__ == "__main__":
    test_api_health_and_state()
    print("PASS: Core FastAPI API & Telemetry endpoints verified.")
