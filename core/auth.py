"""Shared local authentication, Origin, and Host validation for HTTP and WebSocket.

Localhost alone is not protection: any web page open in a browser can reach
http://127.0.0.1:8765 and ws://127.0.0.1:8765/ws. Every /api route and /ws
socket requires:
  1. An allowed loopback Host header (127.0.0.1, localhost, [::1]).
  2. If an Origin header is present, an allowed loopback Origin.
  3. A valid per-launch random token via X-Oryon-Token header, query param
     `token`, or HttpOnly SameSite=Strict `oryon_session` cookie.
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from urllib.parse import urlparse

from fastapi import Request, WebSocket

from core.config import ROOT_DIR

TOKEN_HEADER = "x-oryon-token"
SESSION_COOKIE = "oryon_session"
TOKEN_FILE = ROOT_DIR / "data" / ".session_token"
CONFIRM_TTL_SECONDS = 60.0

ALLOWED_HOSTS = {"127.0.0.1", "localhost", "::1"}
_SESSION_TOKEN: str | None = None


def get_session_token() -> str:
    """Return the active per-launch token (creating and persisting it once)."""
    global _SESSION_TOKEN
    env_tok = os.environ.get("ORYON_AUTH_TOKEN", "").strip()
    if env_tok:
        _SESSION_TOKEN = env_tok
        return env_tok
    if _SESSION_TOKEN:
        return _SESSION_TOKEN
    _SESSION_TOKEN = secrets.token_urlsafe(32)
    try:
        TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
        TOKEN_FILE.write_text(_SESSION_TOKEN, encoding="utf-8")
        try:
            os.chmod(TOKEN_FILE, 0o600)
        except OSError:
            pass
    except OSError:
        # Still keep the token in memory even if disk is read-only.
        pass
    return _SESSION_TOKEN


def _extract_hostname(host_header: str) -> str:
    raw = (host_header or "").strip().lower()
    if not raw:
        return ""
    if raw.startswith("["):
        end = raw.find("]")
        return raw[1:end] if end > 1 else ""
    return raw.split(":", 1)[0]


def is_allowed_host(host_header: str) -> bool:
    return _extract_hostname(host_header) in ALLOWED_HOSTS


def is_allowed_origin(origin_header: str | None) -> bool:
    if not origin_header:
        return True
    parsed = urlparse(origin_header.strip())
    if parsed.scheme not in ("http", "https"):
        return False
    return (parsed.hostname or "").lower() in ALLOWED_HOSTS


def _tokens_match(candidate: str | None) -> bool:
    if not candidate:
        return False
    return secrets.compare_digest(candidate.strip(), get_session_token())


def check_http_request(request: Request) -> tuple[bool, int, str]:
    """Validate Host, Origin, and token for an HTTP request."""
    host = request.headers.get("host", "")
    if not is_allowed_host(host):
        return False, 403, f"Forbidden host: {host or 'missing'}"
    origin = request.headers.get("origin")
    if origin and not is_allowed_origin(origin):
        return False, 403, "Forbidden origin"
    token = (
        request.headers.get(TOKEN_HEADER)
        or request.cookies.get(SESSION_COOKIE)
        or request.query_params.get("token")
    )
    if not _tokens_match(token):
        return False, 401, "Missing or invalid ORYON session token"
    return True, 200, "ok"


def check_ws_request(ws: WebSocket) -> tuple[bool, str]:
    """Validate Host, Origin, and token for a WebSocket handshake."""
    host = ws.headers.get("host", "")
    if not is_allowed_host(host):
        return False, f"Forbidden host: {host or 'missing'}"
    origin = ws.headers.get("origin")
    if origin and not is_allowed_origin(origin):
        return False, "Forbidden origin"
    token = (
        ws.headers.get(TOKEN_HEADER)
        or ws.cookies.get(SESSION_COOKIE)
        or ws.query_params.get("token")
    )
    if not _tokens_match(token):
        return False, "Missing or invalid ORYON session token"
    return True, "ok"
