"""Tests for ORYON SQLite Memory, NFC normalization, Harness Draft Memory, and Tool Safety Gate."""

from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.harness import OryonHarness
from core.memory import OryonMemory
from core.state import OryonStateMachine
from tools.registry import TIER_CONFIRM, TIER_FORBIDDEN, TIER_READ_ONLY, ToolRegistry


def test_memory_nfc_and_draft_comparison() -> None:
    with tempfile.TemporaryDirectory() as td:
        mem = OryonMemory(Path(td) / "test.db")
        mem.add_alias("app", "യൂട്യൂബ്", "youtube", "ml")
        aliases = mem.list_aliases("app")
        assert any(a["target"] == "youtube" for a in aliases)

        harness = OryonHarness(mem)

        async def fast_cand() -> str:
            return "ഗെമ്മ നാല് പ്രതികരണം"

        async def empty_cand() -> str:
            return ""

        res = asyncio.run(
            harness.compare_candidates(
                "Test prompt",
                [("gemma4:e4b", fast_cand), ("empty", empty_cand)],
            )
        )
        assert res["winner"]["model_name"] == "gemma4:e4b"
        drafts = mem.list_drafts(res["task_id"])
        assert len(drafts) == 2
        assert sum(d["selected"] for d in drafts) == 1

        exported = mem.export_all()
        assert len(exported["draft_memory"]) == 2
        mem.delete_all()
        assert mem.list_drafts() == []


def test_safety_gate_tiers() -> None:
    with tempfile.TemporaryDirectory() as td:
        mem = OryonMemory(Path(td) / "gate.db")
        sm = OryonStateMachine()
        reg = ToolRegistry(mem, sm)

        @reg.register("read_ping", tier=TIER_READ_ONLY)
        def read_ping() -> str:
            return "pong"

        @reg.register("danger_send", tier=TIER_CONFIRM)
        def danger_send(msg: str) -> str:
            return f"sent:{msg}"

        @reg.register("forbidden_shell", tier=TIER_FORBIDDEN)
        def forbidden_shell(cmd: str) -> str:
            return cmd

        async def _run() -> None:
            r0 = await reg.execute("read_ping")
            assert r0["ok"] and r0["data"] == "pong"

            r3 = await reg.execute("forbidden_shell", {"cmd": "whoami"})
            assert not r3["ok"] and r3.get("blocked")

            # Tier 2 times out cleanly when unconfirmed
            r2_deny = await reg.execute("danger_send", {"msg": "hi"}, confirm_timeout=0.15)
            assert not r2_deny["ok"] and r2_deny.get("requires_confirmation")

            # Tier 2 succeeds when explicitly approved
            async def _approve() -> None:
                while not sm.pending_confirmations:
                    await asyncio.sleep(0.01)
                conf = next(iter(sm.pending_confirmations.values()))
                conf.approved = True
                conf.event.set()

            t = asyncio.create_task(_approve())
            r2_ok = await reg.execute("danger_send", {"msg": "hi"}, confirm_timeout=2.0)
            await t
            assert r2_ok["ok"] and r2_ok["data"] == "sent:hi"

        asyncio.run(_run())
        audits = mem.list_audit()
        assert len(audits) == 4
