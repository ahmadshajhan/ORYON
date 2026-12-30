"""Gate: the local WebSocket must reject strangers.  Run from the repo root:  python tools/agent/ws_gate.py

A web page in your browser can open ws://127.0.0.1:8765/ws. It must be refused.
Test-only: it opens and closes a connection, and sends no commands.
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.dont_write_bytecode = True
from fastapi.testclient import TestClient  # noqa: E402
from starlette.websockets import WebSocketDisconnect  # noqa: E402

from core.app import app  # noqa: E402

CASES = {
    "foreign website origin, no token": {"origin": "https://attacker.example"},
    "no origin, no token": {},
}


def accepted(headers):
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    try:
        with client.websocket_connect("/ws", headers=headers) as ws:
            ws.receive_json()
        return True
    except WebSocketDisconnect:
        return False


def main():
    failed = 0
    for name, headers in CASES.items():
        bad = accepted(headers)
        failed += bad
        print(f"{'FAIL' if bad else 'PASS'}  {name}: {'accepted' if bad else 'refused'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
