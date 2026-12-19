"""Free Google Cloud OAuth 2.0 (Desktop + PKCE + loopback) & Secret Service token storage."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core.config import ROOT_DIR, load_config
from core.platform import delete_secret, get_secret, set_secret


DRAFTS_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
]
FULL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.send",
]
TOKEN_SECRET_KEY = "gmail_oauth_token_json"


class GmailAuthError(RuntimeError):
    """Raised when Gmail OAuth token is missing, expired, or revoked (invalid_grant)."""


def scopes_for_mode(mode: str) -> list[str]:
    return FULL_SCOPES if str(mode).lower().strip() == "full" else DRAFTS_SCOPES


def print_setup_guide() -> None:
    guide = (ROOT_DIR / "docs" / "GMAIL_SETUP.md").read_text(encoding="utf-8")
    print(guide)


def run_pkce_auth(client_secret_path: Path | None = None, mode: str | None = None) -> dict[str, Any]:
    """Run loopback 127.0.0.1 PKCE OAuth flow and store refresh token in OS keyring/chmod-600."""
    from google_auth_oauthlib.flow import InstalledAppFlow

    cfg = load_config().get("mail", {})
    mail_mode = mode or cfg.get("mode", "drafts")
    secret_path = Path(client_secret_path or (ROOT_DIR / cfg.get("client_secrets_path", "data/mail/client_secret.json")))
    if not secret_path.exists():
        raise FileNotFoundError(
            f"OAuth client file not found at {secret_path}. Run `oryon mail guide` for free Google Cloud setup steps."
        )

    scopes = scopes_for_mode(mail_mode)
    flow = InstalledAppFlow.from_client_secrets_file(
        str(secret_path),
        scopes=scopes,
        autogenerate_code_verifier=True,
    )
    creds = flow.run_local_server(
        host="127.0.0.1",
        port=0,
        access_type="offline",
        prompt="consent",
        open_browser=True,
    )
    storage = set_secret(TOKEN_SECRET_KEY, creds.to_json())
    return {
        "ok": True,
        "mode": mail_mode,
        "scopes": scopes,
        "storage": storage,
        "has_refresh_token": bool(creds.refresh_token),
    }


def load_gmail_credentials(mode: str | None = None):
    """Load OAuth credentials from OS keyring/encrypted store; refresh cleanly or signal invalid_grant."""
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    cfg = load_config().get("mail", {})
    mail_mode = mode or cfg.get("mode", "drafts")
    raw = get_secret(TOKEN_SECRET_KEY)
    if not raw:
        return None
    try:
        info = json.loads(raw)
        creds = Credentials.from_authorized_user_info(info, scopes=scopes_for_mode(mail_mode))
    except Exception as exc:
        raise GmailAuthError(f"Corrupt Gmail token state: {exc}") from exc

    if creds.valid:
        return creds

    if creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            set_secret(TOKEN_SECRET_KEY, creds.to_json())
            return creds
        except RefreshError as exc:
            err_msg = str(exc)
            delete_secret(TOKEN_SECRET_KEY)
            if "invalid_grant" in err_msg.lower():
                raise GmailAuthError(
                    "invalid_grant: Gmail token expired or revoked (check 7-day Testing cap -> publish app to In production, or re-run `oryon mail auth`)."
                ) from exc
            raise GmailAuthError(f"Gmail token refresh failed: {err_msg}") from exc
    return None


def auth_status() -> dict[str, Any]:
    """Return safe boolean status without ever returning token values."""
    cfg = load_config().get("mail", {})
    mode = cfg.get("mode", "drafts")
    raw = get_secret(TOKEN_SECRET_KEY)
    secret_file = ROOT_DIR / cfg.get("client_secrets_path", "data/mail/client_secret.json")
    has_refresh = False
    if raw:
        try:
            has_refresh = bool(json.loads(raw).get("refresh_token"))
        except Exception:
            has_refresh = False
    return {
        "mode": mode,
        "client_secret_present": secret_file.exists(),
        "authorized": bool(raw),
        "has_refresh_token": has_refresh,
        "scopes": scopes_for_mode(mode),
    }
