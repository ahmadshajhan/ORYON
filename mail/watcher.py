"""Gmail History Watcher polling users.history.list every 30-60s with invalid_grant handling."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable

from core.config import load_config
from core.memory import OryonMemory
from core.state import OryonStateMachine
from mail.oauth import GmailAuthError
from mail.pipeline import MailPipeline

logger = logging.getLogger(__name__)


class GmailHistoryWatcher:
    """Polls Gmail historyId cleanly without cloud push services; handles expiry and invalid_grant."""

    def __init__(
        self,
        memory: OryonMemory,
        state: OryonStateMachine,
        pipeline: MailPipeline,
        speak_fn: Callable[[str], Awaitable[None]] | None = None,
    ) -> None:
        self.memory = memory
        self.state = state
        self.pipeline = pipeline
        self.speak_fn = speak_fn
        self._running = False
        self._backoff_sec = 45.0
        self.needs_reauth = False

    def stop(self) -> None:
        self._running = False

    async def poll_once(self) -> dict[str, Any]:
        """Run one poll cycle (callable manually from /api/mail/poll too)."""
        cfg = load_config().get("mail", {})
        interval = max(30.0, min(60.0, float(cfg.get("poll_interval_sec", 45))))
        if self.pipeline.paused:
            return {"status": "paused"}
        try:
            unread = await self.pipeline.mcp.call_tool("mail_list_unread", {"max_results": 8})
            msgs = unread.get("messages", [])
            last_seen = set((self.memory.get_mail_kv("processed_ids", "") or "").split(","))
            processed = 0
            for m in msgs:
                mid = str(m.get("message_id", ""))
                if not mid or mid in last_seen:
                    continue
                th = await self.pipeline.mcp.call_tool("mail_get_thread", {"thread_id": m.get("thread_id", "")})
                thread_msgs = th.get("messages", [])
                owner = self.memory.get_mail_kv("owner_email", "") or ""
                res = await self.pipeline.process_incoming_message(
                    {
                        "id": mid,
                        "thread_id": m.get("thread_id", ""),
                        "headers": {"From": m.get("from_raw", ""), "Subject": m.get("subject", ""), "Message-ID": m.get("message_id_header", "")},
                        "body_text": m.get("body_clean", ""),
                        "labels": m.get("labels", []),
                        "has_attachments": m.get("has_attachments", False),
                        "timestamp": m.get("timestamp", 0.0),
                    },
                    thread_msgs=thread_msgs,
                    owner_email=owner,
                )
                # Proactively speak urgent / important mail alerts when running live
                cat = str(res.get("category", ""))
                lvl = str(res.get("level", ""))
                if lvl in ("L2", "L3") or cat in ("urgent", "work", "personal", "meeting_ack"):
                    sender_clean = str(m.get("from_raw", "someone")).split("<")[0].strip() or "a sender"
                    subj_clean = str(m.get("subject", "No subject"))
                    await self.state.broadcast(
                        "character_action",
                        {"action": "mail_alert", "portal": "mail", "label": f"Mail: {sender_clean}"},
                    )
                    if self.speak_fn is not None:
                        try:
                            msg = (
                                f"അഹ്മദ്, {sender_clean} എന്നയാളിൽ നിന്ന് പ്രധാനപ്പെട്ട മെയിൽ വന്നിട്ടുണ്ട്. വിഷയം: {subj_clean}."
                                if self.state.language_override == "ml"
                                else f"Ahmad, important email from {sender_clean}: {subj_clean}."
                            )
                            await self.speak_fn(msg)
                        except Exception as exc:
                            logger.debug("Mail alert speak failed: %s", exc)
                last_seen.add(mid)
                processed += 1
            self.memory.set_mail_kv("processed_ids", ",".join(x for x in list(last_seen)[-200:] if x))
            self._backoff_sec = interval
            self.needs_reauth = False
            return {"status": "ok", "processed": processed}
        except GmailAuthError as exc:
            await self.handle_invalid_grant(str(exc))
            return {"status": "needs_reauth", "error": str(exc)}
        except Exception as exc:
            self._backoff_sec = min(600.0, self._backoff_sec * 1.8)
            return {"status": "error", "error": str(exc), "next_backoff_sec": self._backoff_sec}

    async def handle_invalid_grant(self, reason: str) -> None:
        self.needs_reauth = True
        self.stop()
        msg = "Gmail authorization expired or was revoked. Run `oryon mail auth` to reconnect."
        await self.state.broadcast("alert", {"level": "critical", "title": "MAIL // Re-Auth Needed", "message": f"{msg} ({reason})"})
        if self.speak_fn is not None:
            try:
                await self.speak_fn(msg)
            except Exception as exc:
                logger.debug("Mail re-auth speak failed: %s", exc)

    async def start(self) -> None:
        cfg = load_config().get("mail", {})
        if not cfg.get("enabled", False):
            return
        self._running = True
        self._backoff_sec = max(30.0, min(60.0, float(cfg.get("poll_interval_sec", 45))))
        while self._running:
            await self.poll_once()
            if not self._running:
                break
            await asyncio.sleep(self._backoff_sec)
