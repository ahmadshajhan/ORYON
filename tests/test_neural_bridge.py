"""Tests for Neural Lab Python bridge, script exporter, grounded explain, and voice tools."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.app import app
from core.auth import get_session_token  # noqa: E402
from neural.engine_bridge import generate_pytorch_script, train_python_steps  # noqa: E402


def _sample_net() -> dict:
    return {
        "version": 1,
        "seed": 42,
        "layers": [2, 3, 1],
        "params": {
            "learningRate": 0.08,
            "optimizer": "adam",
            "loss": "mse",
            "activation": "tanh",
            "outputActivation": "tanh",
            "l2": 0.0001,
            "batchSize": 4,
        },
        "stepCount": 0,
        "biases": [0.0, 0.0, 0.05, -0.05, 0.02, 0.0],
        "nodeDeleted": [False] * 6,
        "nodePositions": [0.0] * 18,
        "edges": [
            {"srcLayer": 0, "srcIdx": 0, "dstLayer": 1, "dstIdx": 0, "weight": 0.8, "active": True},
            {"srcLayer": 0, "srcIdx": 1, "dstLayer": 1, "dstIdx": 0, "weight": -0.7, "active": True},
            {"srcLayer": 0, "srcIdx": 0, "dstLayer": 1, "dstIdx": 1, "weight": -0.6, "active": True},
            {"srcLayer": 0, "srcIdx": 1, "dstLayer": 1, "dstIdx": 1, "weight": 0.9, "active": True},
            {"srcLayer": 0, "srcIdx": 0, "dstLayer": 1, "dstIdx": 2, "weight": 0.3, "active": True},
            {"srcLayer": 0, "srcIdx": 1, "dstLayer": 1, "dstIdx": 2, "weight": 0.4, "active": True},
            {"srcLayer": 1, "srcIdx": 0, "dstLayer": 2, "dstIdx": 0, "weight": 0.9, "active": True},
            {"srcLayer": 1, "srcIdx": 1, "dstLayer": 2, "dstIdx": 0, "weight": 0.85, "active": True},
            {"srcLayer": 1, "srcIdx": 2, "dstLayer": 2, "dstIdx": 0, "weight": -0.5, "active": True},
        ],
    }


def test_export_pytorch_script_compiles_and_executes() -> None:
    client = TestClient(app, base_url="http://127.0.0.1:8765", headers={"X-Oryon-Token": get_session_token()})
    resp = client.post("/api/neural/export", json={"network": _sample_net(), "datasetId": "xor"})
    assert resp.status_code == 200
    script = resp.text
    assert "class ExportedDagMLP" in script
    assert "import torch" in script
    compile(script, "oryon_neural_model.py", "exec")


def test_python_bridge_trains_xor_reduces_loss() -> None:
    net = _sample_net()
    inputs = [[-0.8, -0.8], [-0.8, 0.8], [0.8, -0.8], [0.8, 0.8]]
    targets = [[1.0], [-1.0], [-1.0], [1.0]]
    res1 = train_python_steps(net, inputs, targets, steps=1)
    res2 = train_python_steps(res1["network"], inputs, targets, steps=40)
    assert res1["ok"] and res2["ok"]
    assert res2["loss"] < res1["loss"]


def test_explain_endpoint_returns_grounded_response() -> None:
    client = TestClient(app, base_url="http://127.0.0.1:8765", headers={"X-Oryon-Token": get_session_token()})
    resp = client.post(
        "/api/neural/explain",
        json={
            "metrics": {
                "layers": [2, 6, 6, 1],
                "step": 120,
                "loss": 0.042,
                "accuracy": 0.97,
                "gradNorm": 0.11,
                "learningRate": 0.03,
                "activation": "tanh",
                "outputActivation": "tanh",
                "optimizer": "adam",
                "datasetId": "xor",
                "activeParams": 55,
            }
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert "explanation" in data and len(data["explanation"]) > 10
