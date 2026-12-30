"""ORYON state machine, telemetry timings, and event bus."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Awaitable

logger = logging.getLogger(__name__)


class AssistantState(str, Enum):
    LOADING = "LOADING"
    SLEEP = "SLEEP"
    LISTENING = "LISTENING"
    THINKING = "THINKING"
    DOING = "DOING"
    SPEAKING = "SPEAKING"
    FOLLOW_UP = "FOLLOW_UP"
    ERROR = "ERROR"


@dataclass
class TurnTimings:
    wake_ms: float = 0.0
    vad_ms: float = 0.0
    stt_ms: float = 0.0
    llm_ttft_ms: float = 0.0
    tts_first_chunk_ms: float = 0.0
    total_ms: float = 0.0

    def to_dict(self) -> dict[str, float]:
        return {
            "wake_ms": round(self.wake_ms, 1),
            "vad_ms": round(self.vad_ms, 1),
            "stt_ms": round(self.stt_ms, 1),
            "llm_ttft_ms": round(self.llm_ttft_ms, 1),
            "tts_first_chunk_ms": round(self.tts_first_chunk_ms, 1),
            "total_ms": round(self.total_ms, 1),
        }


@dataclass
class PendingConfirmation:
    action_id: str
    tool_name: str
    tier: int
    summary: str
    args: dict[str, Any]
    created_at: float = field(default_factory=time.time)
    event: asyncio.Event = field(default_factory=asyncio.Event)
    approved: bool | None = None

    def is_expired(self, ttl_seconds: float = 60.0) -> bool:
        return (time.time() - self.created_at) >= ttl_seconds


class OryonStateMachine:
    """Coordinates ORYON state transitions, audio barge-in, and HUD event broadcasts."""

    def __init__(self) -> None:
        self.state: AssistantState = AssistantState.LOADING
        self.status_detail: str = "Starting ORYON core services..."
        self.last_timings: TurnTimings = TurnTimings()
        self.audio_level: float = 0.0
        self.active_scene: str = "world"
        self.active_theme: str = "POLAR_NIGHT"
        self.language_override: str = "auto"
        self.privacy_screen: bool = False
        self.cancel_generation: int = 0
        self._listeners: list[Callable[[dict[str, Any]], Awaitable[None]]] = []
        self.pending_confirmations: dict[str, PendingConfirmation] = {}

    def subscribe(self, fn: Callable[[dict[str, Any]], Awaitable[None]]) -> None:
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable[[dict[str, Any]], Awaitable[None]]) -> None:
        if fn in self._listeners:
            self._listeners.remove(fn)

    def expire_stale_confirmations(self, ttl_seconds: float = 60.0) -> list[str]:
        expired: list[str] = []
        for aid, conf in list(self.pending_confirmations.items()):
            if conf.is_expired(ttl_seconds):
                conf.approved = False
                conf.event.set()
                self.pending_confirmations.pop(aid, None)
                expired.append(aid)
        return expired

    async def broadcast(self, event_type: str, payload: dict[str, Any]) -> None:
        msg = {"type": event_type, "ts": time.time(), **payload}
        for listener in list(self._listeners):
            try:
                await listener(msg)
            except Exception as exc:
                logger.warning("State broadcast listener failed for %s: %s", event_type, exc)

    async def set_state(self, new_state: AssistantState, reason: str = "", detail: str = "") -> None:
        self.state = new_state
        if detail:
            self.status_detail = detail
        elif reason:
            self.status_detail = reason
        await self.broadcast("state", {"state": new_state.value, "reason": reason, "detail": self.status_detail})

    def _abort_cpp_automation(self) -> None:
        try:
            from tools.automation_cpp import get_automation_bridge
            get_automation_bridge().abort()
        except Exception as exc:
            logger.debug("C++ automation abort skipped: %s", exc)

    async def trigger_barge_in(self, reason: str = "barge_in") -> int:
        self.cancel_generation += 1
        self._abort_cpp_automation()
        for conf in list(self.pending_confirmations.values()):
            if conf.approved is None:
                conf.approved = False
                conf.event.set()
        await self.set_state(AssistantState.LISTENING, reason=reason)
        await self.broadcast("stop_speech", {"reason": reason, "generation": self.cancel_generation})
        return self.cancel_generation

    async def trigger_kill_switch(self) -> int:
        self.cancel_generation += 1
        self._abort_cpp_automation()
        for conf in list(self.pending_confirmations.values()):
            if conf.approved is None:
                conf.approved = False
                conf.event.set()
        await self.set_state(AssistantState.SLEEP, reason="kill_switch")
        await self.broadcast("kill_switch", {"generation": self.cancel_generation})
        return self.cancel_generation
