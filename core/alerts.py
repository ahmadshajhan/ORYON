"""Proactive telemetry, battery percentage, local time, and reminder alert engine."""

from __future__ import annotations

import asyncio
import datetime
from typing import Any, Awaitable, Callable

from core.config import load_config
from core.memory import OryonMemory
from core.platform import is_linux, send_desktop_notification
from core.state import OryonStateMachine
from tools.system_tools import get_system_telemetry


class ProactiveAlertEngine:
    """Monitors battery, power state, reminders, VRAM/thermals, and time alerts."""

    def __init__(
        self,
        memory: OryonMemory,
        state: OryonStateMachine,
        speak_fn: Callable[[str], Awaitable[None]] | None = None,
    ) -> None:
        self.memory = memory
        self.state = state
        self.speak_fn = speak_fn
        self._running = False
        self._last_plugged: bool | None = None
        self._low_warned = False
        self._crit_warned = False
        self._last_hour_announced: int | None = None

    async def start(self) -> None:
        self._running = True
        while self._running:
            try:
                await self._tick()
            except Exception:
                pass
            await asyncio.sleep(5.0)

    def stop(self) -> None:
        self._running = False

    async def _emit_alert(self, level: str, title: str, message: str, speak: bool = False) -> None:
        await self.state.broadcast("alert", {"level": level, "title": title, "message": message})
        if is_linux() and level in ("warn", "critical"):
            urg = "critical" if level == "critical" else "normal"
            send_desktop_notification(f"ORYON: {title}", message, urgency=urg)
        if speak and self.speak_fn is not None:
            try:
                await self.speak_fn(message)
            except Exception:
                pass

    async def _tick(self) -> None:
        cfg = load_config().get("alerts", {})
        telem = get_system_telemetry()
        await self.state.broadcast("telemetry", telem)

        if not cfg.get("enabled", True):
            return

        # Battery & AC status checks
        bat = telem.get("battery") or {}
        pct = bat.get("percent")
        plugged = bat.get("plugged_in")

        if plugged is not None:
            if self._last_plugged is not None and plugged != self._last_plugged and cfg.get("announce_power_changes", True):
                if plugged:
                    await self._emit_alert("info", "Power Connected", f"AC power connected. Battery at {pct}%.", speak=True)
                    self._low_warned = False
                    self._crit_warned = False
                else:
                    await self._emit_alert("warn", "On Battery", f"Running on battery power at {pct}%.", speak=True)
            self._last_plugged = plugged

        if pct is not None and not plugged:
            crit_th = float(cfg.get("battery_critical_threshold", 10))
            low_th = float(cfg.get("battery_low_threshold", 20))
            if pct <= crit_th and not self._crit_warned:
                self._crit_warned = True
                await self._emit_alert("critical", "Critical Battery", f"Battery critical at {pct}%. Connect charger now.", speak=True)
            elif pct <= low_th and not self._low_warned:
                self._low_warned = True
                await self._emit_alert("warn", "Low Battery", f"Battery is at {pct}%.", speak=True)

        # Hourly time chime (optional)
        now = datetime.datetime.now()
        if cfg.get("hourly_time_chime", False) and now.minute == 0 and self._last_hour_announced != now.hour:
            self._last_hour_announced = now.hour
            await self._emit_alert("info", "Time Signal", f"The time is {now.strftime('%I:%M %p')}.", speak=True)

        # Due reminders
        import time

        now_ts = time.time()
        for rem in self.memory.list_reminders(status="pending"):
            if rem["due_at"] <= now_ts:
                self.memory.update_reminder_status(rem["id"], "triggered")
                await self._emit_alert("warn", "Reminder", f"Reminder: {rem['title']}", speak=True)
                await self.state.broadcast("reminders_updated", {"reminders": self.memory.list_reminders("pending")})
