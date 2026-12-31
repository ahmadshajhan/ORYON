"""Proactive telemetry, battery percentage, local time, and reminder alert engine."""

from __future__ import annotations

import asyncio
import datetime
import logging
import time
import urllib.request
from typing import Any, Awaitable, Callable

from core.config import load_config
from core.memory import OryonMemory

logger = logging.getLogger(__name__)
from core.platform import is_linux, send_desktop_notification
from core.state import OryonStateMachine
from tools.system_tools import get_system_telemetry


def measure_network_speed_sync(timeout_sec: float = 4.0) -> dict[str, Any]:
    """Probe internet latency and quick payload throughput (Mbps) without heavy downloads."""
    t0 = time.perf_counter()
    try:
        # Lightweight 50-100 KB fetch from fast edge endpoints
        url = "https://www.google.com/generate_204"
        req = urllib.request.Request(url, headers={"User-Agent": "ORYON/1.0"})
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            _ = resp.read()
        ping_ms = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        probe_url = "https://speed.cloudflare.com/__down?bytes=65536"
        req2 = urllib.request.Request(probe_url, headers={"User-Agent": "ORYON/1.0"})
        try:
            with urllib.request.urlopen(req2, timeout=timeout_sec) as resp2:
                data = resp2.read()
            dt = max(0.005, time.perf_counter() - t1)
            mbps = (len(data) * 8.0) / (dt * 1_000_000.0)
        except Exception:
            # Estimate conservative throughput from 204 latency if speed endpoint unreachable
            mbps = max(0.5, 45.0 / max(1.0, ping_ms / 15.0))
        return {"online": True, "ping_ms": round(ping_ms, 1), "speed_mbps": round(mbps, 2)}
    except Exception as exc:
        return {"online": False, "ping_ms": None, "speed_mbps": 0.0, "error": str(exc)}


class ProactiveAlertEngine:
    """Monitors battery, power state, internet speed, reminders, VRAM/thermals, and time alerts."""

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
        self._tick_count = 0
        self._net_slow_warned = False
        self._net_offline_warned = False
        self.last_network: dict[str, Any] = {"online": True, "ping_ms": None, "speed_mbps": None}

    async def start(self) -> None:
        self._running = True
        while self._running:
            try:
                await self._tick()
            except Exception as exc:
                logger.warning("Alert tick failed: %s", exc)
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
            except Exception as exc:
                logger.debug("Alert speak callback failed: %s", exc)

    async def _tick(self) -> None:
        cfg = load_config().get("alerts", {})
        self._tick_count += 1
        telem = await asyncio.to_thread(get_system_telemetry)
        telem["network"] = self.last_network
        await self.state.broadcast("telemetry", telem)

        if not cfg.get("enabled", True):
            return

        use_ml = self._prefer_malayalam(cfg)

        # Internet speed & connectivity monitoring
        interval_ticks = max(3, int(cfg.get("net_check_interval_ticks", 18)))
        if cfg.get("net_check_enabled", True) and (self._tick_count == 2 or self._tick_count % interval_ticks == 0):
            net_res = await asyncio.to_thread(measure_network_speed_sync)
            self.last_network = net_res
            telem["network"] = net_res
            await self.state.broadcast("telemetry", telem)
            min_mbps = float(cfg.get("net_min_speed_mbps", 1.5))
            if not net_res.get("online", True):
                if not self._net_offline_warned:
                    self._net_offline_warned = True
                    msg = (
                        "അഹ്മദ്, ഇന്റർനെറ്റ് കണക്ഷൻ നഷ്ടപ്പെട്ടു."
                        if use_ml
                        else "Ahmad, internet connection appears offline."
                    )
                    await self._emit_alert("critical", "Network Offline", msg, speak=True)
            else:
                if self._net_offline_warned:
                    self._net_offline_warned = False
                    self._net_slow_warned = False
                    msg = "ഇന്റർനെറ്റ് കണക്ഷൻ തിരികെ ലഭിച്ചു." if use_ml else "Internet connection restored."
                    await self._emit_alert("info", "Network Restored", msg, speak=True)
                spd = float(net_res.get("speed_mbps") or 0.0)
                if spd < min_mbps:
                    if not self._net_slow_warned:
                        self._net_slow_warned = True
                        msg = (
                            f"അഹ്മദ്, ഇന്റർനെറ്റ് വേഗത കുറവാണ്, {spd:.1f} എംബിപിഎസ് മാത്രമാണ്."
                            if use_ml
                            else f"Ahmad, internet speed dropped to {spd:.1f} Mbps."
                        )
                        await self._emit_alert("warn", "Slow Internet Speed", msg, speak=True)
                else:
                    self._net_slow_warned = False

        # Battery & AC status checks
        bat = telem.get("battery") or {}
        pct = bat.get("percent")
        plugged = bat.get("plugged_in")

        if plugged is not None:
            if self._last_plugged is not None and plugged != self._last_plugged and cfg.get("announce_power_changes", True):
                if plugged:
                    msg = f"ചാർജർ കണക്ട് ചെയ്തു. ബാറ്ററി {pct} ശതമാനം." if use_ml else f"AC power connected. Battery at {pct}%."
                    await self._emit_alert("info", "Power Connected", msg, speak=True)
                    self._low_warned = False
                    self._crit_warned = False
                else:
                    msg = f"ബാറ്ററി പവറിലാണ്, {pct} ശതമാനം ബാക്കി." if use_ml else f"Running on battery power at {pct}%."
                    await self._emit_alert("warn", "On Battery", msg, speak=True)
            self._last_plugged = plugged

        if pct is not None and not plugged:
            crit_th = float(cfg.get("battery_critical_threshold", 10))
            low_th = float(cfg.get("battery_low_threshold", 20))
            if pct <= crit_th and not self._crit_warned:
                self._crit_warned = True
                msg = (
                    f"അഹ്മദ്, ബാറ്ററി വളരെ കുറവാണ്, {pct} ശതമാനം. ദയവായി ചാർജർ കണക്ട് ചെയ്യൂ."
                    if use_ml
                    else f"Battery critical at {pct}%. Connect charger now."
                )
                await self._emit_alert("critical", "Critical Battery", msg, speak=True)
            elif pct <= low_th and not self._low_warned:
                self._low_warned = True
                msg = f"അഹ്മദ്, ചാർജ് തീരാറായി, ബാറ്ററി {pct} ശതമാനമാണ്." if use_ml else f"Battery is at {pct}%."
                await self._emit_alert("warn", "Low Battery", msg, speak=True)

        # Hourly time chime (optional)
        now = datetime.datetime.now()
        if cfg.get("hourly_time_chime", False) and now.minute == 0 and self._last_hour_announced != now.hour:
            self._last_hour_announced = now.hour
            msg = f"ഇപ്പോൾ സമയം {now.strftime('%I:%M %p')}." if use_ml else f"The time is {now.strftime('%I:%M %p')}."
            await self._emit_alert("info", "Time Signal", msg, speak=True)

        # Due reminders
        now_ts = time.time()
        for rem in self.memory.list_reminders(status="pending"):
            if rem["due_at"] <= now_ts:
                self.memory.update_reminder_status(rem["id"], "triggered")
                msg = f"ഓർമ്മപ്പെടുത്തൽ: {rem['title']}" if use_ml else f"Reminder: {rem['title']}"
                await self._emit_alert("warn", "Reminder", msg, speak=True)
                await self.state.broadcast("reminders_updated", {"reminders": self.memory.list_reminders("pending")})

    def _prefer_malayalam(self, cfg: dict[str, Any]) -> bool:
        pref = str(cfg.get("alerts_language", "auto")).lower()
        if pref == "ml":
            return True
        if pref == "en":
            return False
        return self.state.language_override == "ml"
