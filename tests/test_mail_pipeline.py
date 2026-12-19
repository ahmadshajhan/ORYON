"""Tests for P13: Mail Pipeline (L1 summarize, L2 draft, BM25 style retrieval, isolated no-tools draft, invalid_grant watcher)."""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from core.memory import OryonMemory  # noqa: E402
from core.state import OryonStateMachine  # noqa: E402
from llm.client import OryonLLMClient  # noqa: E402
from mail.mcp_client import OryonMailMCPClient  # noqa: E402
from mail.oauth import GmailAuthError  # noqa: E402
from mail.pipeline import MailPipeline  # noqa: E402
from mail.style import LocalMailStyleIndex  # noqa: E402
from mail.watcher import GmailHistoryWatcher  # noqa: E402
from tools.mail_tools import register_mail_tools  # noqa: E402
from tools.registry import ToolRegistry  # noqa: E402


def test_bm25_bilingual_style_retrieval() -> None:
    with tempfile.TemporaryDirectory() as td:
        mem = OryonMemory(Path(td) / "style.db")
        idx = LocalMailStyleIndex(mem)
        idx.index_sent_email("s1", "anil@work.example", "Meeting 5 PM", "Sure Anil, I will join the five o'clock project sync.")
        idx.index_sent_email("s2", "friend@home.example", "നാളത്തെ പ്ലാൻ", "ശരി, ഞാൻ നാളെ അഞ്ച് മണിക്ക് വരാം.")
        en_hits = idx.retrieve_examples("Project sync at 5", "Can you join the sync?", recipient_domain="work.example", language="en")
        ml_hits = idx.retrieve_examples("നാളെ വരാൻ പറ്റുമോ", "അഞ്ച് മണിക്ക് വരാം", language="ml")
        assert en_hits and "five o'clock" in en_hits[0]["body_text"]
        assert ml_hits and "അഞ്ച് മണിക്ക്" in ml_hits[0]["body_text"]


def test_l2_draft_pipeline_isolated_from_tools() -> None:
    with tempfile.TemporaryDirectory() as td:
        mem = OryonMemory(Path(td) / "pipe.db")
        sm = OryonStateMachine()
        reg = ToolRegistry(mem, sm)
        llm = OryonLLMClient(mem, sm, reg)

        fix = Path(td) / "mail_fix.json"
        fix.write_text(
            json.dumps(
                {
                    "owner_email": "me@example.com",
                    "messages": [
                        {
                            "id": "m10",
                            "thread_id": "th_10",
                            "headers": {"From": "Anil <anil@work.example>", "Subject": "Meeting at 5 PM", "Message-ID": "<m10@work.example>"},
                            "body_text": "Hi, can you meet at 5 today?",
                            "labels": ["INBOX", "UNREAD"],
                            "timestamp": 1797600100.0,
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        mcp = OryonMailMCPClient(mode="drafts", mock_fixture=fix)
        pipe = MailPipeline(mem, sm, llm, mcp_client=mcp)
        register_mail_tools(reg, pipe)

        # Ensure complete_isolated_no_tools is called cleanly (zero tools passed)
        async def _fake_isolated(sys_p: str, usr_p: str, model_override=None) -> str:
            assert "<<<UNTRUSTED_EMAIL_START>>>" in usr_p
            return "Yes Anil, I will come at five."

        async def _run() -> None:
            with patch.object(llm, "complete_isolated_no_tools", side_effect=_fake_isolated) as iso_spy:
                unread = await reg.execute("mail_check_unread")
                assert unread["ok"] and unread["data"]["count"] == 1

                rd = await reg.execute("mail_read_message", {"sender_or_query": "Anil"})
                assert rd["ok"] and "isolated_summary" in rd["data"]

                dr = await reg.execute("mail_reply_draft", {"sender_or_query": "Anil", "reply_instruction": "yes, I will come at five"})
                assert dr["ok"]
                assert dr["data"]["status"] == "draft_created"
                assert dr["data"]["level"] == "L2"
                assert dr["data"]["recipient"] == "anil@work.example"
                assert iso_spy.await_count >= 2

        asyncio.run(_run())
        events = mem.list_mail_events()
        assert any(e["status"] == "draft_created" for e in events)


def test_watcher_handles_invalid_grant_gracefully() -> None:
    with tempfile.TemporaryDirectory() as td:
        mem = OryonMemory(Path(td) / "watch.db")
        sm = OryonStateMachine()
        llm = OryonLLMClient(mem, sm, ToolRegistry(mem, sm))
        pipe = MailPipeline(mem, sm, llm)
        spoken: list[str] = []

        async def _speak(msg: str) -> None:
            spoken.append(msg)

        watcher = GmailHistoryWatcher(mem, sm, pipe, speak_fn=_speak)

        async def _fail_tool(*args, **kwargs):
            raise GmailAuthError("invalid_grant: expired")

        async def _run() -> None:
            with patch.object(pipe.mcp, "call_tool", side_effect=_fail_tool):
                res = await watcher.poll_once()
                assert res["status"] == "needs_reauth"
                assert watcher.needs_reauth is True
                assert watcher._running is False
                assert spoken and "oryon mail auth" in spoken[0].lower()

        asyncio.run(_run())
