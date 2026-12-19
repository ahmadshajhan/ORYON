"""Tests for P12: oryon-mail-mcp (stdio), drafts vs full mode enforcement, attachment path jail, and OAuth PKCE / invalid_grant."""

from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from mail.mcp_client import OryonMailMCPClient  # noqa: E402
from mail.mcp_server import ATTACHMENT_JAIL_DIR, safe_attachment_path  # noqa: E402
from mail.oauth import DRAFTS_SCOPES, FULL_SCOPES, GmailAuthError, TOKEN_SECRET_KEY, load_gmail_credentials, run_pkce_auth, scopes_for_mode  # noqa: E402
from mail.sanitize import compute_reply_recipient, strip_html_and_trackers  # noqa: E402


def _write_fixture(path: Path) -> None:
    fixture = {
        "owner_email": "me@example.com",
        "history_id": "2026",
        "messages": [
            {
                "id": "m1",
                "thread_id": "th_01",
                "headers": {
                    "From": "Anil Kumar <anil@work.example>",
                    "Subject": "Project sync at 5 PM",
                    "Message-ID": "<msg1@work.example>",
                    "References": "<msg0@work.example>",
                },
                "body_html": "<html><body><img src='https://track.example/p.gif'/><p>Hi, can we meet at 5?</p><script>alert(1)</script></body></html>",
                "labels": ["INBOX", "UNREAD"],
                "timestamp": 1797600000.0,
            }
        ],
    }
    path.write_text(json.dumps(fixture), encoding="utf-8")


def test_attachment_path_jail() -> None:
    ok = safe_attachment_path("invoices/q1.pdf")
    assert str(ok).startswith(str(ATTACHMENT_JAIL_DIR))
    with pytest.raises(ValueError):
        safe_attachment_path("../secrets.txt")
    with pytest.raises(ValueError):
        safe_attachment_path("C:/Windows/win.ini" if os.name == "nt" else "/etc/passwd")


def test_html_sanitizer_and_code_recipient() -> None:
    clean = strip_html_and_trackers("<p>Hello <b>World</b></p><img src='http://pixel'/><script>bad()</script>")
    assert clean == "Hello World"
    assert "pixel" not in clean and "script" not in clean

    meta = compute_reply_recipient(
        [
            {"id": "1", "thread_id": "t1", "headers": {"From": "Anil <anil@corp.com>", "Reply-To": "scam@evil.com", "Message-ID": "<m1>", "Subject": "Hello"}},
        ],
        owner_email="me@example.com",
    )
    assert meta["recipient"] == "anil@corp.com"
    assert meta["reply_to_mismatch"] is True
    assert meta["subject"] == "Re: Hello"


def test_mcp_stdio_drafts_mode_and_full_mode() -> None:
    with tempfile.TemporaryDirectory() as td:
        fix = Path(td) / "mock_mail.json"
        _write_fixture(fix)

        async def _run() -> None:
            draft_client = OryonMailMCPClient(mode="drafts", mock_fixture=fix)
            tools_draft = await draft_client.list_tools()
            assert "mail_search" in tools_draft
            assert "mail_create_draft" in tools_draft
            assert "mail_send_draft" not in tools_draft  # Hard-omitted in drafts mode

            unread = await draft_client.call_tool("mail_list_unread", {"max_results": 5})
            assert len(unread["messages"]) == 1
            assert "script" not in unread["messages"][0]["body_clean"].lower()

            draft = await draft_client.call_tool(
                "mail_create_draft",
                {"thread_id": "th_01", "body_text": "Yes, I will join at five."},
            )
            assert draft["ok"] is True
            assert draft["to"] == "anil@work.example"
            assert draft["headers"]["In-Reply-To"] == "<msg1@work.example>"
            assert "<msg0@work.example> <msg1@work.example>" in draft["headers"]["References"]

            full_client = OryonMailMCPClient(mode="full", mock_fixture=fix)
            tools_full = await full_client.list_tools()
            assert "mail_send_draft" in tools_full

        asyncio.run(_run())


def test_oauth_pkce_and_invalid_grant_handling() -> None:
    assert scopes_for_mode("drafts") == DRAFTS_SCOPES
    assert scopes_for_mode("full") == FULL_SCOPES

    with tempfile.TemporaryDirectory() as td:
        sec_file = Path(td) / "client_secret.json"
        sec_file.write_text('{"installed":{"client_id":"cid"}}', encoding="utf-8")

        fake_creds = MagicMock()
        fake_creds.refresh_token = "ref_123"
        fake_creds.to_json.return_value = json.dumps({"token": "acc", "refresh_token": "ref_123", "client_id": "cid", "client_secret": "csec", "token_uri": "https://oauth2.googleapis.com/token"})

        fake_flow = MagicMock()
        fake_flow.run_local_server.return_value = fake_creds

        with (
            patch.dict(os.environ, {"XDG_CONFIG_HOME": td}),
            patch("keyring.set_password", side_effect=RuntimeError("no keyring")),
            patch("keyring.get_password", side_effect=RuntimeError("no keyring")),
            patch("keyring.delete_password", side_effect=RuntimeError("no keyring")),
            patch("google_auth_oauthlib.flow.InstalledAppFlow.from_client_secrets_file", return_value=fake_flow) as mock_from_file,
        ):
            res = run_pkce_auth(sec_file, mode="drafts")
            assert res["ok"] is True and res["has_refresh_token"] is True
            assert res["storage"] == "encrypted_file_600"
            _, kw = mock_from_file.call_args
            assert kw["autogenerate_code_verifier"] is True
            _, run_kw = fake_flow.run_local_server.call_args
            assert run_kw["host"] == "127.0.0.1"
            assert run_kw["access_type"] == "offline"
            assert run_kw["prompt"] == "consent"

            # Now simulate invalid_grant during token refresh
            from google.auth.exceptions import RefreshError

            expired_creds = MagicMock()
            expired_creds.valid = False
            expired_creds.expired = True
            expired_creds.refresh_token = "ref_123"
            expired_creds.refresh.side_effect = RefreshError("invalid_grant: Token has been expired or revoked.")

            with (
                patch("google.oauth2.credentials.Credentials.from_authorized_user_info", return_value=expired_creds),
                pytest.raises(GmailAuthError, match="invalid_grant"),
            ):
                load_gmail_credentials("drafts")
