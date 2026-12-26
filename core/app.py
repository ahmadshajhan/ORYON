"""ORYON Core FastAPI + WebSocket Orchestrator."""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

_SELF_DIR = str(Path(__file__).resolve().parent)
_ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path = [p for p in sys.path if p != _SELF_DIR]
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from audio.capture import AudioPipeline
from core.alerts import ProactiveAlertEngine
from core.config import ROOT_DIR, load_config
from core.harness import OryonHarness
from core.memory import OryonMemory, nfc
from core.privacy import sanitize_ui_payload, sanitize_ui_text
from core.state import AssistantState, OryonStateMachine, TurnTimings
from core.world_engine import get_world_engine
from llm.client import OryonLLMClient
from mail.oauth import auth_status
from mail.pipeline import MailPipeline
from mail.policy import load_mail_rules, save_mail_rules
from mail.triage_net import TriageNet
from mail.watcher import GmailHistoryWatcher
from neural.engine_bridge import (
    GROUNDED_EXPLAIN_SYSTEM_PROMPT,
    build_grounded_explain_prompt,
    generate_pytorch_script,
    train_python_steps,
)
from tools.builtin_tools import register_all_tools
from tools.mail_tools import register_mail_tools
from tools.neural_tools import register_neural_tools
from tools.registry import ToolRegistry
from tools.system_tools import get_system_telemetry, search_user_files
from tts.router import TTSRouter


SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?।|\n])\s+")


class ChatRequest(BaseModel):
    text: str
    language: str = "auto"
    speak: bool = True
    model: str | None = None


class ConfirmRequest(BaseModel):
    approved: bool


class AliasRequest(BaseModel):
    kind: str = "app"
    alias: str
    target: str
    language: str = "auto"


class HarnessNoteRequest(BaseModel):
    namespace: str = "user"
    mem_key: str
    content: str


class CompareRequest(BaseModel):
    prompt: str
    models: list[str] | None = None


def _is_dev_mode() -> bool:
    return bool(load_config().get("assistant", {}).get("dev_mode", False))


class OryonRuntime:
    def __init__(self) -> None:
        self.memory = OryonMemory()
        self.state = OryonStateMachine()
        self.harness = OryonHarness(self.memory)
        self.registry = ToolRegistry(self.memory, self.state)
        self.tts = TTSRouter(self.state)
        register_all_tools(self.registry, self.memory, self.state, speak_callback=self.speak_alert)
        self.llm = OryonLLMClient(self.memory, self.state, self.registry)
        self.mail_pipeline = MailPipeline(self.memory, self.state, self.llm)
        register_mail_tools(self.registry, self.mail_pipeline)
        register_neural_tools(self.registry, self.state, llm_client=self.llm)
        saved_triage = json.loads(self.memory.get_mail_kv("triage_weights", "{}") or "{}")
        self.triage_net = TriageNet(state=saved_triage or None)
        self.mail_watcher = GmailHistoryWatcher(self.memory, self.state, self.mail_pipeline, speak_fn=self.speak_alert)
        self.alerts = ProactiveAlertEngine(self.memory, self.state, speak_fn=self.speak_alert)
        self.audio = AudioPipeline(
            self.state,
            on_utterance=self._on_voice_utterance,
            is_hud_connected=lambda: bool(self._ws_clients),
        )
        self.session_id = uuid.uuid4().hex[:10]
        self._ws_clients: set[WebSocket] = set()
        self._bg_tasks: list[asyncio.Task[Any]] = []

        self.state.active_theme = str(self.memory.get_pref("theme", load_config().get("hud", {}).get("default_theme", "POLAR_NIGHT")))
        self.state.active_scene = "world"
        self.state.subscribe(self._on_event)

    async def _rig_stream_loop(self) -> None:
        """Stream 30 Hz native C++ robotics joint state to connected HUD clients (zero CPU when idle)."""
        eng = get_world_engine()
        while True:
            if self._ws_clients and self.state.active_scene == "world":
                speaking = self.state.state == AssistantState.SPEAKING
                user_spk = self.state.state == AssistantState.LISTENING and self.state.audio_level > 0.04
                thinking = self.state.state == AssistantState.THINKING
                eng.set_attention(
                    look_x=getattr(self, "_look_x", 0.0),
                    look_y=getattr(self, "_look_y", 0.0),
                    user_speaking=user_spk,
                    thinking=thinking,
                )
                eng.step(audio_level=self.state.audio_level, is_speaking=speaking, altitude=getattr(self, "_world_alt", 0.0))
                rig = eng.get_rig()
                if rig.get("backend") == "cpp_native":
                    payload = json.dumps({"type": "world_rig", **rig})
                    for ws in list(self._ws_clients):
                        try:
                            await ws.send_text(payload)
                        except Exception:
                            self._ws_clients.discard(ws)
                await asyncio.sleep(0.033)
            else:
                await asyncio.sleep(0.25)

    async def _on_event(self, event: dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        safe_event = sanitize_ui_payload(event, dev_mode=_is_dev_mode())
        payload = json.dumps(safe_event, ensure_ascii=False)
        for ws in list(self._ws_clients):
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._ws_clients.discard(ws)

    async def speak_alert(self, message: str) -> None:
        await self.tts.speak(message, language="auto")

    async def _finish_fast_reply(
        self,
        clean_in: str,
        reply: str,
        lang_code: str,
        speak: bool,
        timings: TurnTimings,
        t0: float,
    ) -> dict[str, Any]:
        """Broadcast instant fast-path reply immediately and play cloned voice cleanly without blocking UI."""
        await self.state.broadcast("transcript_token", {"text": reply})
        timings.total_ms = (time.perf_counter() - t0) * 1000.0
        self.state.last_timings = timings
        self.memory.add_turn(self.session_id, clean_in, reply, lang_code, timings.to_dict())
        await self.state.broadcast("transcript_done", {"text": reply, "timings": timings.to_dict()})
        if speak:
            cancel_gen = self.state.cancel_generation

            async def _speak_bg() -> None:
                if self.state.cancel_generation != cancel_gen:
                    return
                await self.tts.speak(reply, language=lang_code)

            asyncio.create_task(_speak_bg())
        else:
            always_listen = bool(load_config().get("audio", {}).get("always_listen_owner", True))
            await self.state.set_state(
                AssistantState.LISTENING if always_listen else AssistantState.FOLLOW_UP,
                reason="reply_done",
            )
        return {"text": reply, "timings": timings.to_dict()}

    async def _on_voice_utterance(self, text: str, lang: str, pre_timings: dict[str, float]) -> None:
        cleaned = nfc((text or "").strip())
        # Ignore 1-char / filler noise bursts so random room sounds never trigger LLM/tool leaks!
        noise_tokens = {"", "ഉ", "എ", "അ", "ആ", "ഇ", "ഈ", "ഉം", "സ്", "പ", "ക", "മ", "ന", "യ", "വ"}
        if len(cleaned) < 2 or cleaned in noise_tokens:
            return
        await self.handle_user_turn(cleaned, language=lang, speak=True, pre_timings=pre_timings)

    async def handle_user_turn(
        self,
        text: str,
        language: str = "auto",
        speak: bool = True,
        pre_timings: dict[str, float] | None = None,
        model_override: str | None = None,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        timings = TurnTimings(
            wake_ms=float((pre_timings or {}).get("wake_ms", 0.0)),
            vad_ms=float((pre_timings or {}).get("vad_ms", 0.0)),
            stt_ms=float((pre_timings or {}).get("stt_ms", 0.0)),
        )
        lang = language if language != "auto" else self.state.language_override
        clean_in = nfc(text.strip())
        await self.state.set_state(AssistantState.THINKING, reason="llm_turn")
        await self.state.broadcast("transcript_user", {"text": clean_in, "language": lang})

        # Check if user confirmed/rejected a pending Tier 2 action via voice
        if self.state.pending_confirmations:
            low = clean_in.lower()
            yes_words = ("yes", "confirm", "approve", "proceed", "ok", "അതെ", "ശരി", "ചെയ്യൂ")
            no_words = ("no", "cancel", "stop", "reject", "വേണ്ട", "നിർത്തൂ", "റദ്ദാക്കൂ")
            for conf in list(self.state.pending_confirmations.values()):
                if any(w in low for w in yes_words):
                    conf.approved = True
                    conf.event.set()
                    return {"text": "Confirmed.", "timings": timings.to_dict()}
                if any(w in low for w in no_words):
                    conf.approved = False
                    conf.event.set()
                    return {"text": "Cancelled.", "timings": timings.to_dict()}

        # Deterministic Creator Identity Response (owner Ahmad)
        low_creator = clean_in.lower()
        creator_triggers = (
            "who made you",
            "who created you",
            "who built you",
            "who developed you",
            "who is your creator",
            "who is your maker",
            "made you",
            "നിന്നെ ഉണ്ടാക്കിയത്",
            "ആരാണ് നിന്നെ ഉണ്ടാക്കിയത്",
            "ആരാ നിന്നെ ഉണ്ടാക്കിയത്",
            "നിന്നെ നിർമ്മിച്ചത്",
            "ninne aara undakkiyath",
            "undakkiyath aara",
        )
        # Deterministic fast paths for instant (<5ms) voice & UI feedback!
        has_ml_fast = lang == "ml" or any(0x0D00 <= ord(ch) <= 0x0D7F for ch in clean_in)
        fast_lang = "ml" if has_ml_fast else "en"
        owner_display = str(load_config().get("assistant", {}).get("owner_name", "Ahmad"))
        owner_ml = "അഹ്മദ്" if owner_display == "Ahmad" else owner_display

        if any(k in low_creator for k in ("speak in english", "switch to english", "talk in english", "reply in english", "english only", "english mode", "ഇംഗ്ലീഷിൽ സംസാരി", "ഇംഗ്ലീഷ് മോഡ്")):
            self.state.language_override = "en"
            self.memory.set_pref("language", "en")
            await self.state.broadcast("language", {"language": "en"})
            return await self._finish_fast_reply(
                clean_in,
                f"Sure {owner_display}, I will speak in English from now on.",
                "en", speak, timings, t0,
            )
        if any(k in low_creator for k in ("speak in malayalam", "switch to malayalam", "talk in malayalam", "reply in malayalam", "malayalam only", "malayalam mode", "മലയാളത്തിൽ സംസാരി", "മലയാളം മോഡ്")):
            self.state.language_override = "ml"
            self.memory.set_pref("language", "ml")
            await self.state.broadcast("language", {"language": "ml"})
            return await self._finish_fast_reply(
                clean_in,
                f"ശരി, ഇനി മുതൽ ഞാൻ മലയാളത്തിൽ മാത്രം സംസാരിക്കാം, {owner_ml}.",
                "ml", speak, timings, t0,
            )
        if any(k in low_creator for k in ("auto language", "both languages", "bilingual mode", "ഓട്ടോ ലാംഗ്വേജ്")):
            self.state.language_override = "auto"
            self.memory.set_pref("language", "auto")
            await self.state.broadcast("language", {"language": "auto"})
            return await self._finish_fast_reply(
                clean_in,
                f"Auto language mode enabled, {owner_display}. I will reply in whichever language you speak.",
                "en", speak, timings, t0,
            )

        if any(trig in low_creator for trig in creator_triggers):
            creator_name = str(load_config().get("assistant", {}).get("creator_name", "Ahmad"))
            creator_reply = (
                f"{creator_name} ആണ് എന്നെ ഉണ്ടാക്കിയത്."
                if creator_name != "Ahmad"
                else ("അഹ്മദ് ആണ് എന്നെ ഉണ്ടാക്കിയത്." if has_ml_fast else "Ahmad created me.")
            )
            return await self._finish_fast_reply(clean_in, creator_reply, fast_lang, speak, timings, t0)

        stripped_low = low_creator.strip(" .,!?")
        if stripped_low in ("hi", "hello", "hey", "hey oryon", "hi oryon", "hello oryon", "oryon", "ഹലോ", "നമസ്കാരം", "ഹായ്", "ഓറിയോൺ"):
            greet = f"ഹലോ {owner_ml}, ഞാൻ കേൾക്കുന്നുണ്ട്. പറയൂ." if has_ml_fast else f"Hey {owner_display}, I am right here and listening."
            return await self._finish_fast_reply(clean_in, greet, fast_lang, speak, timings, t0)

        if any(k in low_creator for k in ("what time", "time now", "tell me the time", "സമയം എത്ര", "സമയം എന്താ", "സമയമെത്ര", "ഇപ്പോൾ സമയം")):
            local_t = get_system_telemetry().get("local_time", "")
            fast_reply = f"ഇപ്പോൾ സമയം {local_t} ആണ്, {owner_ml}." if has_ml_fast else f"It is {local_t}, {owner_display}."
            return await self._finish_fast_reply(clean_in, fast_reply, fast_lang, speak, timings, t0)

        if any(k in low_creator for k in ("what date", "today's date", "date today", "what day is it", "ഇന്നത്തെ തീയതി", "തീയതി എത്ര", "ഏത് ദിവസം")):
            telem_d = get_system_telemetry()
            wd = telem_d.get("weekday", "")
            dt_str = telem_d.get("date", "")
            fast_reply = f"ഇന്ന് {dt_str} ആണ്, {owner_ml}." if has_ml_fast else f"Today is {wd}, {dt_str}, {owner_display}."
            return await self._finish_fast_reply(clean_in, fast_reply, fast_lang, speak, timings, t0)

        if any(k in low_creator for k in ("battery percent", "battery status", "battery level", "how much battery", "ബാറ്ററി എത്ര", "ചാർജ് എത്ര", "ബാറ്ററി")):
            bat = get_system_telemetry().get("battery") or {}
            pct = bat.get("percent", 100)
            chg = bool(bat.get("plugged_in"))
            fast_reply = (
                f"ബാറ്ററി {pct} ശതമാനം ആണ്, {'ചാർജർ കണക്ട് ചെയ്തിട്ടുണ്ട്' if chg else 'ബാറ്ററി പവറിലാണ്'}, {owner_ml}."
                if has_ml_fast
                else f"Battery is at {pct} percent and {'charging' if chg else 'on battery power'}, {owner_display}."
            )
            return await self._finish_fast_reply(clean_in, fast_reply, fast_lang, speak, timings, t0)

        if any(k in low_creator for k in ("gpu status", "gpu usage", "ram usage", "memory usage", "cpu usage", "ജിപിയു", "റാം")):
            telem_g = get_system_telemetry()
            gpu = telem_g.get("gpu") or {}
            gpu_u = gpu.get("gpu_util_percent", 0)
            vram_m = gpu.get("vram_used_mb", 0)
            vram_t = gpu.get("vram_total_mb", 0)
            cpu_u = telem_g.get("cpu_percent", 0)
            ram_u = telem_g.get("ram_percent", 0)
            fast_reply = (
                f"സി പി യു {cpu_u:.0f} ശതമാനം, റാം {ram_u:.0f} ശതമാനം, ജി പി യു {gpu_u:.0f} ശതമാനം ആണ്, {owner_ml}."
                if has_ml_fast
                else f"CPU {cpu_u:.0f} percent, RAM {ram_u:.0f} percent, GPU {gpu_u:.0f} percent ({vram_m} of {vram_t} MB VRAM), {owner_display}."
            )
            return await self._finish_fast_reply(clean_in, fast_reply, fast_lang, speak, timings, t0)

        if any(k in low_creator for k in ("take screenshot", "take a screenshot", "screenshot", "സ്ക്രീൻഷോട്ട്")):
            await self.registry.execute("screenshot", {})
            fast_reply = f"സ്ക്രീൻഷോട്ട് എടുത്തു, {owner_ml}." if has_ml_fast else f"Screenshot saved, {owner_display}."
            return await self._finish_fast_reply(clean_in, fast_reply, fast_lang, speak, timings, t0)

        # Instant volume & media keys
        if any(k in low_creator for k in ("volume up", "increase volume", "turn it up", "ശബ്ദം കൂട്ട", "സൗണ്ട് കൂട്ട")):
            await self.registry.execute("media_control", {"action": "volume_up", "steps": 4})
            return await self._finish_fast_reply(
                clean_in,
                f"ശബ്ദം കൂട്ടി, {owner_ml}." if has_ml_fast else f"Volume up, {owner_display}.",
                fast_lang, speak, timings, t0,
            )
        if any(k in low_creator for k in ("volume down", "decrease volume", "turn it down", "ശബ്ദം കുറ", "സൗണ്ട് കുറ")):
            await self.registry.execute("media_control", {"action": "volume_down", "steps": 4})
            return await self._finish_fast_reply(
                clean_in,
                f"ശബ്ദം കുറച്ചു, {owner_ml}." if has_ml_fast else f"Volume down, {owner_display}.",
                fast_lang, speak, timings, t0,
            )
        if any(k in low_creator for k in ("mute", "unmute", "മ്യൂട്ട്")):
            await self.registry.execute("media_control", {"action": "mute", "steps": 1})
            return await self._finish_fast_reply(
                clean_in,
                f"മ്യൂട്ട് മാറ്റി, {owner_ml}." if has_ml_fast else f"Toggled mute, {owner_display}.",
                fast_lang, speak, timings, t0,
            )

        # Instant 3D world / space / planet / digging / planting / climbing / coconuts / fishing / stop-and-return (EN + ML)
        # PRIORITY 0: Return to Earth / go outside / exit space or station (checked BEFORE generic "തിരിച്ച് വര" / "climb"!)
        exit_space_keys = (
            "back to earth", "return to earth", "return from space", "leave space station", "leave station",
            "exit space", "exit station", "get out of space", "get out of station", "go outside", "step outside",
            "come outside", "come out", "back to village", "return to village", "back to ground", "land now",
            "snow village", "മഞ്ഞു ഗ്രാമം", "താഴേക്ക് വാ",
            "പുറത്തിറങ്ങ", "പുറത്ത് ഇറങ്ങ", "പുറത്തേക്ക്", "പുറത്തുപോ", "സ്പേസിൽ നിന്ന് പുറ", "സ്റ്റേഷനിൽ നിന്ന് പുറ",
            "ഭൂമിയിലേക്ക് തിരിച്ച്", "ഭൂമിയിലേക്ക് തിരിച്ചു", "ഭൂമിയിൽ തിരിച്ച്", "ഭൂമിയിൽ തിരിച്ചു",
        )
        if any(k in low_creator for k in exit_space_keys) or low_creator.strip() in ("outside", "exit", "ഇറങ്ങൂ", "ഇറങ്ങ്", "പുറത്തിറങ്ങൂ"):
            await self.state.broadcast("world_interact", {"action": "rocket_land"})
            await self.registry.execute("hud_show", {"scene": "world", "target": "village"})
            get_world_engine().set_portal("center")
            await self.state.broadcast("character_action", {"action": "village_home", "portal": "center"})
            return await self._finish_fast_reply(
                clean_in,
                f"പുറത്തിറങ്ങി തിരിച്ച് ഗ്രാമത്തിൽ എത്തി, {owner_ml}." if has_ml_fast else f"Exiting space and heading back outside to the village, {owner_display}.",
                fast_lang, speak, timings, t0,
            )
        # PRIORITY 1: Put tool back / stop action / come back & stand still (checked BEFORE "മഴു" / "climb"!)
        stop_put_back_keys = (
            "put the axe back", "put axe back", "put away axe", "put tool back", "put away tool",
            "drop axe", "drop the axe", "drop tool", "put down axe", "put down the axe",
            "stop digging", "stop climbing", "stop fishing", "stop working",
            "come back and stand", "stand still", "stand here", "return to center", "reset position",
            "തിരിച്ചു വെക്ക", "തിരിച്ചു വയ്ക്ക", "തിരിച്ച് വെക്ക", "തിരിച്ച് വയ്ക്ക",
            "താഴെ വെക്ക", "താഴെ വയ്ക്ക", "മഴു വെക്ക", "മഴു വയ്ക്ക", "മഴു മാറ്റ", "മഴു തിരിച്ചു", "മഴു താഴെ",
            "തിരിച്ചു വര", "തിരിച്ച് വര", "തിരിച്ചു വന്ന്", "തിരിച്ച് വന്ന്", "വന്ന് നിൽ", "വന്നു നിൽ",
            "നിൽക്കൂ", "നിൽക്ക്", "നിർത്തൂ", "മതിയാക്കൂ",
        )
        if any(k in low_creator for k in stop_put_back_keys) or low_creator.strip() in ("stop", "return", "come back", "stand", "നിർത്തു", "മതി"):
            await self.state.broadcast("world_interact", {"action": "stop_and_return"})
            return await self._finish_fast_reply(
                clean_in,
                f"മഴു തിരിച്ചു വെച്ച് ഞാൻ അവിടെ വന്ന് നിൽക്കുകയാണ്, {owner_ml}." if has_ml_fast else f"Putting the tool away, coming back, and standing right here, {owner_display}.",
                fast_lang, speak, timings, t0,
            )
        # PRIORITY 2: Pick up fallen coconuts & place in basket
        if any(k in low_creator for k in ("pick coconut", "pick up coconut", "collect coconut", "gather coconut", "put coconut", "take coconut", "തേങ്ങ പറിക്ക", "തേങ്ങ പെറുക്ക", "തേങ്ങ എടു", "തേങ്ങ വയ്ക്ക", "തേങ്ങ വെക്ക", "തേങ്ങ കൂട്ട")):
            await self.state.broadcast("world_interact", {"action": "pick_coconuts"})
            return await self._finish_fast_reply(
                clean_in,
                f"തേങ്ങ പെറുക്കി കൊട്ടയിൽ വയ്ക്കുകയാണ്, {owner_ml}!" if has_ml_fast else f"Picking up the fallen coconuts and placing them in the basket, {owner_display}!",
                fast_lang, speak, timings, t0,
            )
        # PRIORITY 3: Climb coconut palm & drop coconuts
        if any(k in low_creator for k in ("drop coconut", "shake coconut", "knock down coconut", "climb and drop", "get coconut", "തേങ്ങ ഇട", "തേങ്ങ വീഴ്ത്ത", "തെങ്ങിൽ കയറി തേങ്ങ")):
            await self.state.broadcast("world_interact", {"action": "drop_coconuts"})
            return await self._finish_fast_reply(
                clean_in,
                f"മഴു മാറ്റി തെങ്ങിൽ കയറി തേങ്ങ ഇടുകയാണ്, {owner_ml}!" if has_ml_fast else f"Climbing the coconut palm and dropping fresh coconuts, {owner_display}!",
                fast_lang, speak, timings, t0,
            )
        # PRIORITY 4B: Observe the Moon using the Telescope inside the Orbital Space Station!
        if any(k in low_creator for k in ("observe the moon", "observe moon", "look at the moon", "look at moon", "telescope", "moon telescope", "watch the moon", "view the moon", "ചന്ദ്രനെ കാണ", "ചന്ദ്രനെ നോക്ക", "ടെലിസ്കോപ്പ")):
            await self.state.broadcast("world_interact", {"action": "observe_moon"})
            return await self._finish_fast_reply(
                clean_in,
                f"സ്പേസ് സ്റ്റേഷനിൽ എത്തി ടെലിസ്കോപ്പിലൂടെ ചന്ദ്രനെ നിരീക്ഷിക്കുകയാണ്, {owner_ml}!" if has_ml_fast else f"Entering the space station and observing the Moon through the telescope, {owner_display}!",
                fast_lang, speak, timings, t0,
            )
        # PRIORITY 4C: Visit and stay inside the Orbital Space Station!
        if any(k in low_creator for k in ("space station", "visit station", "enter station", "inside station", "go to station", "stay in station", "orbital station", "സ്പേസ് സ്റ്റേഷ", "ബഹിരാകാശ നിലയ")):
            await self.state.broadcast("world_interact", {"action": "space_station"})
            return await self._finish_fast_reply(
                clean_in,
                f"റോക്കറ്റിൽ കയറി സ്പേസ് സ്റ്റേഷനുള്ളിൽ എത്തുകയാണ്, {owner_ml}!" if has_ml_fast else f"Boarding the spaceship and heading inside the space station, {owner_display}!",
                fast_lang, speak, timings, t0,
            )
        # PRIORITY 4D: Sit on chair / Stand up / Drive car
        if any(k in low_creator for k in ("sit on the chair", "sit on chair", "sit in the chair", "sit in chair", "take a seat", "have a seat", "sit down", "കസേരയിൽ ഇരിക്ക", "ഇരിക്കൂ", "ഇരിക്ക്")) or low_creator.strip() == "sit":
            await self.state.broadcast("world_interact", {"action": "sit_chair"})
            return await self._finish_fast_reply(
                clean_in,
                f"കസേരയിലേക്ക് നടന്ന് ഇരിക്കുകയാണ്, {owner_ml}." if has_ml_fast else f"Walking over to the chair and taking a seat, {owner_display}.",
                fast_lang, speak, timings, t0,
            )
        if any(k in low_creator for k in ("stand up", "get up", "leave chair", "എഴുന്നേൽക്ക", "എഴുന്നേൽ")):
            await self.state.broadcast("world_interact", {"action": "stand_up"})
            return await self._finish_fast_reply(
                clean_in,
                f"എഴുന്നേറ്റ് നിൽക്കുകയാണ്, {owner_ml}." if has_ml_fast else f"Standing right up, {owner_display}.",
                fast_lang, speak, timings, t0,
            )
        if any(k in low_creator for k in ("drive the car", "drive car", "move the car", "move car", "move vehicle", "start the car", "കാർ ഓടിക്ക", "വണ്ടി ഓടിക്ക")):
            await self.state.broadcast("world_interact", {"action": "drive_car"})
            return await self._finish_fast_reply(
                clean_in,
                f"കാർ സ്റ്റാർട്ട് ചെയ്ത് ഓടിക്കുകയാണ്, {owner_ml}!" if has_ml_fast else f"Starting the car and moving it along the courtyard road, {owner_display}!",
                fast_lang, speak, timings, t0,
            )
        # PRIORITY 5: Fishing in the crystal lake
        if any(k in low_creator for k in ("go fishing", "catch fish", "catch a fish", "fish in lake", "fish at lake", "start fishing", "മീൻ പിടിക്ക", "മീൻ പിടി", "ചൂണ്ടയിട", "ചൂണ്ട ഇട")) or low_creator.strip() in ("fish", "fishing"):
            await self.state.broadcast("world_interact", {"action": "fish"})
            return await self._finish_fast_reply(
                clean_in,
                f"തടാകത്തിലെ പാലത്തിൽ നിന്ന് മീൻ പിടിക്കുകയാണ്, {owner_ml}!" if has_ml_fast else f"Heading to the lake pier to go fishing, {owner_display}!",
                fast_lang, speak, timings, t0,
            )
        if (
            not any(ex in low_creator for ex in ("ഇറങ്ങ", "താഴെ", "തേങ്ങ ഇട", "തേങ്ങ പറിക്ക"))
            and (
                any(k in low_creator for k in ("climb tree", "climb the tree", "climb palm", "climb coconut", "മരം കയറ", "മരത്തിൽ കയറ", "മരം കയ", "തെങ്ങിൽ കയ", "തെങ്ങ് കയ", "തെങ്ങി", "തെങ്ങ്", "മുകളിൽ കയറ"))
                or ("climb" in low_creator and any(w in low_creator for w in ("tree", "palm", "coconut")))
                or low_creator.strip() in ("climb", "കയറൂ", "കയറാൻ")
            )
        ):
            await self.state.broadcast("world_interact", {"action": "climb"})
            return await self._finish_fast_reply(
                clean_in,
                f"തെങ്ങിൽ കയറി മുകളിൽ എത്തുകയാണ്, {owner_ml}!" if has_ml_fast else f"Climbing right up the coconut palm, {owner_display}!",
                fast_lang, speak, timings, t0,
            )
        if any(k in low_creator for k in ("plant a tree", "plant tree", "plant plants", "plant some trees", "grow a tree", "മരം നട", "ചെടി നട", "തൈ നട", "നടാൻ")):
            await self.state.broadcast("world_interact", {"action": "plant"})
            return await self._finish_fast_reply(
                clean_in,
                f"മണ്ണ് കിളച്ച് പുതിയ മരം നടുകയാണ്, {owner_ml}." if has_ml_fast else f"Digging the soil and planting a new tree, {owner_display}.",
                fast_lang, speak, timings, t0,
            )
        dig_negatives = ("തിരിച്ചു", "തിരിച്ച്", "താഴെ", "വയ്ക്ക", "വെക്ക", "മാറ്റ", "നിർത്ത", "put back", "put away", "drop", "down", "stop")
        if (
            not any(neg in low_creator for neg in dig_negatives)
            and (
                any(k in low_creator for k in ("pick up axe", "pick up pickaxe", "use pickaxe", "start digging", "dig soil", "chop wood", "മഴു എടു", "മഴു", "കിളക്ക", "കിളയ്", "കിള", "വെട്ടൂ"))
                or low_creator.strip() in ("dig", "chop", "mine")
            )
        ):
            await self.state.broadcast("world_interact", {"action": "dig"})
            return await self._finish_fast_reply(
                clean_in,
                f"മഴു കയ്യിലെടുത്ത് കിളയ്ക്കുന്നു, {owner_ml}." if has_ml_fast else f"Grabbing the pickaxe and digging right now, {owner_display}.",
                fast_lang, speak, timings, t0,
            )
        if any(k in low_creator for k in ("back to earth", "return to earth", "return from space", "leave space station", "back to village", "return to village", "back to ground", "go home", "land now", "snow village", "മഞ്ഞു ഗ്രാമം", "താഴേക്ക് വാ", "തിരിച്ച് വാ", "ഭൂമിയിലേക്ക് തിരിച്ച്", "ഭൂമിയിൽ തിരിച്ച്")):
            await self.state.broadcast("world_interact", {"action": "rocket_land"})
            await self.registry.execute("hud_show", {"scene": "world", "target": "village"})
            get_world_engine().set_portal("center")
            await self.state.broadcast("character_action", {"action": "village_home", "portal": "center"})
            return await self._finish_fast_reply(
                clean_in,
                f"റോക്കറ്റിൽ തിരിച്ച് ഗ്രാമത്തിൽ എത്തി, {owner_ml}." if has_ml_fast else f"Returning by spaceship and landing back in the village, {owner_display}.",
                fast_lang, speak, timings, t0,
            )
        planet_hit = None
        if any(k in low_creator for k in ("go to mars", "visit mars", "fly to mars", "ചൊവ്വ")):
            planet_hit = ("mars", "Mars", "ചൊവ്വ")
        elif any(k in low_creator for k in ("go to saturn", "visit saturn", "fly to saturn", "ശനി")):
            planet_hit = ("saturn", "Saturn", "ശനി")
        elif any(k in low_creator for k in ("go to moon", "visit moon", "fly to moon", "ചന്ദ്രൻ", "ചന്ദ്രനിൽ")):
            planet_hit = ("moon", "the Moon", "ചന്ദ്രൻ")
        elif any(k in low_creator for k in ("go to earth", "visit earth", "orbit earth", "ഭൂമി")):
            planet_hit = ("earth", "Earth orbit", "ഭൂമിയുടെ ഓർബിറ്റ്")
        if planet_hit is not None:
            pid, pname_en, pname_ml = planet_hit
            auto_ret = any(k in low_creator for k in ("come back", "return", "പോയിട്ട് വര"))
            await self.state.broadcast("world_interact", {"action": "rocket_trip", "planet": pid, "auto_return": auto_ret})
            return await self._finish_fast_reply(
                clean_in,
                f"റോക്കറ്റിൽ കയറി {pname_ml}-ലേക്ക് പോകുകയാണ്, {owner_ml}." if has_ml_fast else f"Boarding the spaceship and flying to {pname_en}, {owner_display}.",
                fast_lang, speak, timings, t0,
            )
        if any(k in low_creator for k in ("go space", "go to space", "go into space", "travel to space", "travel into space", "fly to space", "fly space", "enter spaceship", "board spaceship", "get in spaceship", "get in rocket", "board rocket", "take rocket", "rocket trip", "ascend to space", "open space", "space mode", "to the sky", "go to sky", "ആകാശത്തോട്ട്", "ആകാശത്തേക്ക്", "സ്പേസിലോട്ട്", "സ്പേസിലേക്ക്", "സ്പേസിൽ പോ", "റോക്കറ്റിൽ കയറ", "ബഹിരാകാശത്തേക്ക്", "ബഹിരാകാശത്ത്")):
            auto_ret = any(k in low_creator for k in ("come back", "and back", "round trip", "പോയിട്ട് വര"))
            await self.state.broadcast("world_interact", {"action": "rocket_trip", "planet": "earth", "auto_return": auto_ret})
            return await self._finish_fast_reply(
                clean_in,
                f"റോക്കറ്റിൽ കയറി സ്പേസിലോട്ട് പോകുകയാണ്, {owner_ml}." if has_ml_fast else f"Boarding the spaceship and traveling into space, {owner_display}.",
                fast_lang, speak, timings, t0,
            )

        # Instant common desktop apps
        quick_apps = (
            (("open calculator", "calculator open", "കാൽക്കുലേറ്റർ"), "calculator", "Calculator", "കാൽക്കുലേറ്റർ"),
            (("open notepad", "notepad open", "നോട്ട്പാഡ്"), "notepad", "Notepad", "നോട്ട്പാഡ്"),
            (("open terminal", "terminal open", "ടെർമിനൽ"), "terminal", "Terminal", "ടെർമിനൽ"),
            (("open vscode", "open vs code", "vs code"), "vscode", "VS Code", "വി എസ് കോഡ്"),
            (("open settings", "windows settings", "സെറ്റിംഗ്സ്"), "settings", "Settings", "സെറ്റിംഗ്സ്"),
            (("open explorer", "file explorer", "ഫയൽ മാനേജർ"), "explorer", "File Explorer", "ഫയൽ എക്സ്പ്ലോറർ"),
            (("open chrome", "chrome open", "ക്രോം"), "chrome", "Chrome", "ക്രോം"),
            (("open edge", "edge open"), "edge", "Edge", "എഡ്ജ്"),
        )
        for triggers, app_key, en_label, ml_label in quick_apps:
            if any(tr in low_creator for tr in triggers):
                await self.registry.execute("open_app", {"app_name": app_key})
                return await self._finish_fast_reply(
                    clean_in,
                    f"{ml_label} തുറക്കുന്നു, {owner_ml}." if has_ml_fast else f"Opening {en_label}, {owner_display}.",
                    fast_lang, speak, timings, t0,
                )

        # Deterministic fast path for unified 3D Universe interactions (door, desk, pond, garden, day/night, wave)
        world_cmd: dict[str, Any] | None = None
        world_reply_en = ""
        world_reply_ml = ""
        if any(k in low_creator for k in ("open the door", "open door", "open villa door", "വാതിൽ തുറ")):
            world_cmd = {"action": "door", "open": True}
            world_reply_en = f"Opening the villa door, {owner_display}."
            world_reply_ml = f"വില്ലയുടെ വാതിൽ തുറക്കുന്നു, {owner_ml}."
        elif any(k in low_creator for k in ("close the door", "close door", "shut the door", "വാതിൽ അട")):
            world_cmd = {"action": "door", "open": False}
            world_reply_en = f"Closing the villa door, {owner_display}."
            world_reply_ml = f"വില്ലയുടെ വാതിൽ അടയ്ക്കുന്നു, {owner_ml}."
        elif any(k in low_creator for k in ("go inside", "enter villa", "enter house", "sit at desk", "go to desk", "അകത്തേക്ക് പോ", "ഡെസ്കിൽ ഇരി")):
            world_cmd = {"action": "desk"}
            world_reply_en = f"Heading inside to the AI command desk, {owner_display}."
            world_reply_ml = f"അകത്തെ എഐ ഡെസ്കിലേക്ക് പോകുന്നു, {owner_ml}."
        elif any(k in low_creator for k in ("go to lake", "visit lake", "to the lake", "തടാകത്തിലേക്ക്", "വെള്ളത്തിലേക്ക്", "തടാകം")):
            world_cmd = {"action": "pond"}
            world_reply_en = f"Heading over to the flowing lake, {owner_display}."
            world_reply_ml = f"ഒഴുകുന്ന തടാകത്തിനടുത്തേക്ക് പോകുന്നു, {owner_ml}."
        elif any(k in low_creator for k in ("go to farm", "visit farm", "show farm", "കൃഷിയിടത്തിലേക്ക്", "കൃഷി")):
            world_cmd = {"action": "garden"}
            world_reply_en = f"Walking over to check the farms and crops, {owner_display}."
            world_reply_ml = f"കൃഷിയിടത്തിലേക്ക് നടക്കുന്നു, {owner_ml}."
        elif any(k in low_creator for k in ("go to pond", "walk to pond", "visit pond", "കുളത്തിലേക്ക്")):
            world_cmd = {"action": "pond"}
            world_reply_en = f"Walking over to the courtyard pond, {owner_display}."
            world_reply_ml = f"കുളത്തിനടുത്തേക്ക് നടക്കുന്നു, {owner_display}."
        elif any(k in low_creator for k in ("go to garden", "walk to garden", "visit garden", "പൂന്തോട്ടത്തിലേക്ക്")):
            world_cmd = {"action": "garden"}
            world_reply_en = f"Heading out to the garden, {owner_display}."
            world_reply_ml = f"പൂന്തോട്ടത്തിലേക്ക് പോകുന്നു, {owner_display}."
        elif any(k in low_creator for k in ("night mode", "make it night", "switch to night", "രാത്രിയാക്കൂ")):
            world_cmd = {"action": "time", "mode": "night"}
            world_reply_en = f"Switching the world to starry night, {owner_display}."
            world_reply_ml = f"ലോകം രാത്രി മോഡിലേക്ക് മാറ്റുന്നു, {owner_ml}."
        elif any(k in low_creator for k in ("sunset mode", "make it sunset", "golden hour", "evening mode", "വൈകുന്നേരമാക്കൂ")):
            world_cmd = {"action": "time", "mode": "sunset"}
            world_reply_en = f"Setting the sky to golden sunset, {owner_display}."
            world_reply_ml = f"ആകാശം സന്ധ്യാ വെളിച്ചത്തിലേക്ക് മാറ്റുന്നു, {owner_ml}."
        elif any(k in low_creator for k in ("day mode", "make it day", "morning mode", "make it morning", "പകലാക്കൂ")):
            world_cmd = {"action": "time", "mode": "day"}
            world_reply_en = f"Bringing bright daylight to the world, {owner_display}."
            world_reply_ml = f"ലോകത്ത് പകൽ വെളിച്ചം കൊണ്ടുവരുന്നു, {owner_ml}."
        elif any(k in low_creator for k in ("wave hand", "wave at me", "give me a wave", "കൈ വീശൂ")) or low_creator.strip() == "wave":
            world_cmd = {"action": "wave"}
            world_reply_en = f"Hey {owner_display}!"
            world_reply_ml = f"ഹായ് {owner_ml}!"
        elif any(k in low_creator for k in ("auto mode", "start patrol", "auto patrol", "rl mode", "autonomous mode")):
            world_cmd = {"action": "rl", "enabled": True}
            world_reply_en = f"Starting autonomous RL patrol mode, {owner_display}."
            world_reply_ml = f"ഓട്ടോണോമസ് പട്രോൾ മോഡ് തുടങ്ങുന്നു, {owner_ml}."
        elif any(k in low_creator for k in ("stop patrol", "manual mode", "stop auto")):
            world_cmd = {"action": "rl", "enabled": False}
            world_reply_en = f"Returning to manual mode, {owner_display}."
            world_reply_ml = f"മാനുവൽ മോഡിലേക്ക് മാറ്റുന്നു, {owner_ml}."
        elif any(k in low_creator for k in ("inside view", "look inside", "show interior")):
            world_cmd = {"action": "inside", "enabled": True}
            world_reply_en = f"Moving camera inside the AI villa, {owner_display}."
            world_reply_ml = f"വില്ലയ്ക്കുള്ളിലെ കാഴ്ച കാണിക്കുന്നു, {owner_ml}."
        elif any(k in low_creator for k in ("snow", "make it snow", "let it snow", "മഞ്ഞ്", "സ്നോ")):
            world_cmd = {"action": "weather", "mode": "snow"}
            world_reply_en = f"Starting gentle snowfall across the forest, {owner_display}."
            world_reply_ml = f"കാട്ടിൽ മഞ്ഞ് വീഴ്ച തുടങ്ങുന്നു, {owner_ml}."
        elif any(k in low_creator for k in ("rain", "make it rain", "മഴ")):
            world_cmd = {"action": "weather", "mode": "rain"}
            world_reply_en = f"Starting rain across the valley, {owner_display}."
            world_reply_ml = f"താഴ്‌വരയിൽ മഴ തുടങ്ങുന്നു, {owner_ml}."
        elif any(k in low_creator for k in ("clear weather", "stop rain", "stop snow", "തെളിഞ്ഞ")):
            world_cmd = {"action": "weather", "mode": "clear"}
            world_reply_en = f"Clearing the skies, {owner_display}."
            world_reply_ml = f"ആകാശം തെളിയുന്നു, {owner_display}."

        if world_cmd is not None:
            await self.state.broadcast("world_interact", world_cmd)
            return await self._finish_fast_reply(
                clean_in,
                world_reply_ml if has_ml_fast else world_reply_en,
                fast_lang,
                speak,
                timings,
                t0,
            )

        # Deterministic fast path for YouTube / Trailer / First Video / Gmail / WhatsApp (0ms LLM, reliable window launch!)
        yt_hit = any(
            k in low_creator
            for k in (
                "youtube", "യൂട്യൂബ്", "യൂട്യൂബിൽ", "യൂട്യൂബിലെ", "യൂട്യൂബ", "യുട്യൂബ്",
                "play trailer", "trailer", "ട്രെയിലർ", "first video", "ഫസ്റ്റ് വീഡിയോ", "ആദ്യത്തെ വീഡിയോ",
            )
        )
        if yt_hit and not any(k in low_creator for k in ("who made", "ആരാ", "എന്താ", "പ്രശ്ന")):
            play_verbs = ("play", "search", "song", "video", "trailer", "movie", "music", "പാട്ട്", "ട്രെയിലർ", "വീഡിയോ", "മൂവി", "പ്ലേ", "കാണിക്കൂ")
            wants_play = any(v in low_creator for v in play_verbs)
            wants_first = any(k in low_creator for k in ("first video", "first on youtube", "ഫസ്റ്റ് വീഡിയോ", "ഫസ്റ്റ്", "ആദ്യത്തെ വീഡിയോ", "കിടക്കുന്ന വീഡിയോ"))
            if wants_play and wants_first:
                await self.registry.execute("youtube_search_play", {"query": "", "play_first": True})
                fast_reply = f"യൂട്യൂബിലെ ആദ്യത്തെ വീഡിയോ പ്ലേ ചെയ്യുന്നു, {owner_ml}." if has_ml_fast else f"Playing the first video on YouTube right now, {owner_display}."
            elif wants_play:
                q_clean = re.sub(
                    r"(youtube|യൂട്യൂബിലെ|യൂട്യൂബിൽ|യൂട്യൂബ്|യൂട്യൂബ|യുട്യൂബ്|open|play|search|on|in|the|please|ഒന്ന്|പ്ലേ|ചെയ്യൂ|ചെയ്യ്|ചെയ്യാൻ|പറഞ്ഞ|പറഞ്ഞു|എടുക്കൂ|തുറക്കൂ|കാണിക്കൂ|വേണം|വന്നിട്ടുണ്ട്|അതൊന്ന്|നീ|ഞാൻ)",
                    " ",
                    clean_in,
                    flags=re.IGNORECASE,
                )
                q_clean = re.sub(r"\s+", " ", q_clean).strip(" .,!?")
                if not q_clean and ("trailer" in low_creator or "ട്രെയിലർ" in low_creator):
                    q_clean = "latest movie trailer"
                if q_clean:
                    await self.registry.execute("youtube_search_play", {"query": q_clean, "play_first": True})
                    fast_reply = f"യൂട്യൂബിൽ വീഡിയോ പ്ലേ ചെയ്യുന്നു, {owner_ml}." if has_ml_fast else f"Playing {q_clean} on YouTube, {owner_display}."
                else:
                    await self.registry.execute("open_app", {"app_name": "youtube"})
                    fast_reply = f"യൂട്യൂബ് തുറക്കുന്നു, {owner_ml}." if has_ml_fast else f"Opening YouTube, {owner_display}."
            else:
                await self.registry.execute("open_app", {"app_name": "youtube"})
                fast_reply = f"യൂട്യൂബ് തുറക്കുന്നു, {owner_ml}." if has_ml_fast else f"Opening YouTube, {owner_display}."
            return await self._finish_fast_reply(clean_in, fast_reply, fast_lang, speak, timings, t0)

        # Honest fast path for Send Email / Mail when Gmail OAuth isn't configured yet
        if any(k in low_creator for k in ("send mail", "send an email", "send email", "compose email", "compose mail", "മെയിൽ അയ", "ഇമെയിൽ അയ", "മെയിൽ അയ്ക്ക")):
            mail_auth = auth_status()
            if not mail_auth.get("has_token"):
                from tools.web_media import open_url_safe
                open_url_safe("https://mail.google.com/mail/?view=cm&fs=1")
                fast_reply = (
                    f"ജിമെയിൽ അക്കൗണ്ട് ഇതുവരെ കണക്ട് ചെയ്തിട്ടില്ല, {owner_ml}. ബ്രൗസറിൽ ജിമെയിൽ കമ്പോസ് വിൻഡോ തുറന്നിട്ടുണ്ട്."
                    if has_ml_fast
                    else f"Gmail is not connected yet, {owner_display}. I opened the Gmail compose window in your browser for you."
                )
                return await self._finish_fast_reply(clean_in, fast_reply, fast_lang, speak, timings, t0)

        if any(k in low_creator for k in ("open gmail", "gmail open", "open mail", "ജിമെയിൽ തുറ", "ജിമെയിൽ എടു", "ജിമെയിൽ ഓപ്പൺ", "മെയിൽ എടു")):
            await self.registry.execute("open_app", {"app_name": "gmail"})
            fast_reply = f"ജിമെയിൽ തുറക്കുന്നു, {owner_ml}." if has_ml_fast else f"Opening Gmail, {owner_display}."
            return await self._finish_fast_reply(clean_in, fast_reply, fast_lang, speak, timings, t0)

        if any(k in low_creator for k in ("open whatsapp", "whatsapp open", "വാട്സ്ആപ്പ് തുറ", "വാട്സ്ആപ്പ് എടു", "വാട്സ്ആപ്പ് ഓപ്പൺ")):
            await self.registry.execute("whatsapp_open", {})
            fast_reply = f"വാട്സ്ആപ്പ് തുറക്കുന്നു, {owner_ml}." if has_ml_fast else f"Opening WhatsApp, {owner_display}."
            return await self._finish_fast_reply(clean_in, fast_reply, fast_lang, speak, timings, t0)

        # Deterministic fast path for CORE portal status check (never stall 20s on LLM)
        if any(k in low_creator for k in ("system status check", "system status", "സിസ്റ്റം സ്റ്റാറ്റസ്")):
            telem = get_system_telemetry()
            bat = telem.get("battery") or {}
            bat_pct = bat.get("percent", 100)
            cpu = telem.get("cpu_percent", 0)
            ram = telem.get("ram_percent", 0)
            local_t = telem.get("local_time", "")
            status_reply = (
                f"സിസ്റ്റം എല്ലാം റെഡിയാണ്, {owner_ml}. സമയം {local_t}, ബാറ്ററി {bat_pct} ശതമാനം, സി പി യു {cpu:.0f} ശതമാനം."
                if has_ml_fast
                else f"All systems online, {owner_display}. It is {local_t}, battery {bat_pct} percent, CPU {cpu:.0f} percent, RAM {ram:.0f} percent."
            )
            return await self._finish_fast_reply(clean_in, status_reply, fast_lang, speak, timings, t0)

        cancel_gen = self.state.cancel_generation
        full_reply = ""
        pending_buf = ""
        tts_q: asyncio.Queue[str | None] = asyncio.Queue()
        first_tts_ms = 0.0
        called_tools: set[str] = set()

        all_tool_names = {
            (t.get("function") or {}).get("name", "")
            for t in self.registry.ollama_tools()
            if (t.get("function") or {}).get("name")
        }

        async def _tts_consumer() -> None:
            nonlocal first_tts_ms
            while True:
                sent = await tts_q.get()
                if sent is None:
                    return
                if self.state.cancel_generation != cancel_gen:
                    continue
                # Hard guard: NEVER speak raw tool names like "hud_show" aloud!
                if sent.strip("`.,:;! \t\n") in all_tool_names:
                    continue
                t_seg = time.perf_counter()
                ms = await self.tts.speak(sent, language=lang if lang in ("ml", "en") else "auto")
                if first_tts_ms == 0.0:
                    first_tts_ms = ms or ((time.perf_counter() - t_seg) * 1000.0)

        tts_worker: asyncio.Task[Any] | None = asyncio.create_task(_tts_consumer()) if speak else None

        try:
            async for ev in self.llm.stream_turn(clean_in, language_hint=lang, model_override=model_override):
                if self.state.cancel_generation != cancel_gen:
                    break
                kind = ev["event"]
                if kind == "ttft":
                    timings.llm_ttft_ms = float(ev["ttft_ms"])
                elif kind == "token":
                    tok = ev["text"]
                    full_reply += tok
                    pending_buf += tok
                    await self.state.broadcast("transcript_token", {"text": tok})
                    if speak:
                        parts = SENTENCE_SPLIT_RE.split(pending_buf)
                        if len(parts) > 1:
                            for sent in parts[:-1]:
                                s_clean = sent.strip()
                                if s_clean:
                                    await tts_q.put(s_clean)
                            pending_buf = parts[-1]
                elif kind == "tool_call":
                    called_tools.add(ev["name"])
                    await self.state.set_state(AssistantState.DOING, reason="tool_call", detail=f"Running: {ev['name']}")
                    await self.state.broadcast("tool_call", {"name": ev["name"], "args": ev["args"]})
                elif kind == "tool_result":
                    await self.state.broadcast("tool_result", {"name": ev["name"], "result": ev["result"]})
                elif kind == "done":
                    full_reply = ev["text"]
        except Exception as exc:
            print(f"[CORE] handle_user_turn LLM error: {type(exc).__name__}: {exc}", flush=True)
            await self.state.set_state(AssistantState.ERROR, reason="llm_error", detail=f"AI engine error: {type(exc).__name__}")
            if not full_reply.strip():
                full_reply = (
                    "ക്ഷമിക്കണം അഹ്മദ്, ചെറിയൊരു തകരാറുണ്ടായി. ഒരിക്കൽ കൂടി പറയൂ."
                    if (lang == "ml" or has_ml_fast)
                    else f"Sorry {owner_display}, I hit a quick snag. Please try again."
                )
                pending_buf = full_reply
                await self.state.broadcast("transcript_token", {"text": full_reply})

        if re.match(r"^\s*(?:call:)?[a-z][a-z0-9_]*\s*[{\(].*[}\)]\s*$", full_reply.strip(), re.DOTALL) or '<|"|>' in full_reply:
            full_reply = ""
            pending_buf = ""

        if speak and pending_buf.strip() and self.state.cancel_generation == cancel_gen:
            await tts_q.put(pending_buf.strip())

        if tts_worker is not None:
            await tts_q.put(None)
            await tts_worker

        timings.tts_first_chunk_ms = first_tts_ms
        timings.total_ms = (time.perf_counter() - t0) * 1000.0
        self.state.last_timings = timings

        # Deterministic HUD scene / privacy fallback if view command skipped tool call
        if self.state.cancel_generation == cancel_gen and "hud_show" not in called_tools:
            low_in = clean_in.lower()
            if any(k in low_in for k in ("space", "sky belt", "universe", "cosmos", "ആകാശ", "സ്‌പേസ്", "യൂണിവേഴ്സ്")):
                await self.registry.execute("hud_show", {"scene": "world", "target": "space"})
                called_tools.add("hud_show")
            elif any(k in low_in for k in ("snow world", "winter village", "snow village", "മഞ്ഞു")):
                await self.registry.execute("hud_show", {"scene": "world", "target": "village"})
                called_tools.add("hud_show")
            elif any(k in low_in for k in ("ഭൂമി", "earth")):
                await self.registry.execute("hud_show", {"scene": "earth", "target": "Earth"})
                called_tools.add("hud_show")
            elif any(k in low_in for k in ("saturn", "ശനി", "solar system", "സൗരയൂഥം", "mars", "jupiter")):
                tgt = "Saturn" if ("saturn" in low_in or "ശനി" in low_in) else ""
                await self.registry.execute("hud_show", {"scene": "solar", "target": tgt})
                called_tools.add("hud_show")
            elif any(k in low_in for k in ("mail flow", "മെയിൽ ഫ്ലോ")):
                await self.registry.execute("hud_show", {"scene": "mail", "target": ""})
                called_tools.add("hud_show")
            elif any(k in low_in for k in ("neural lab", "ന്യൂറൽ ലാബ്")):
                await self.registry.execute("hud_show", {"scene": "neural", "target": ""})
                called_tools.add("hud_show")
        if self.state.cancel_generation == cancel_gen and not ({"open_app", "youtube_search_play", "whatsapp_open"} & called_tools):
            low_in = clean_in.lower()
            if any(k in low_in for k in ("open gmail", "open mail", "ജിമെയിൽ തുറക്കൂ", "മെയിൽ എടുക്കൂ", "ജിമെയിൽ ഓപ്പൺ")):
                await self.registry.execute("open_app", {"app_name": "gmail"})
                called_tools.add("open_app")
            elif any(k in low_in for k in ("open youtube", "youtube open", "യൂട്യൂബ് എടുക്കൂ", "യൂട്യൂബ് തുറക്കൂ", "യൂട്യൂബ് ഓപ്പൺ", "ഓപ്പൺ യൂട്യൂബ്", "youtube തുറക്കൂ", "youtube എടുക്കൂ")):
                await self.registry.execute("open_app", {"app_name": "youtube"})
                called_tools.add("open_app")
            elif any(k in low_in for k in ("open whatsapp", "whatsapp open", "വാട്സ്ആപ്പ് എടുക്കൂ", "വാട്സ്ആപ്പ് തുറക്കൂ", "വാട്സ്ആപ്പ് ഓപ്പൺ")):
                await self.registry.execute("whatsapp_open", {})
                called_tools.add("whatsapp_open")
        if self.state.cancel_generation == cancel_gen and "neural_command" not in called_tools:
            low_in = clean_in.lower()
            m_layer = re.search(r"add (?:a )?hidden layer(?: with)?\s*(\d+|eight|six|four|ten|twelve)?\s*(?:neurons?)?", low_in)
            word_nums = {"four": 4, "six": 6, "eight": 8, "ten": 10, "twelve": 12}
            if m_layer:
                raw_n = (m_layer.group(1) or "8").strip()
                sz = int(raw_n) if raw_n.isdigit() else word_nums.get(raw_n, 8)
                await self.registry.execute("neural_command", {"action": "add_layer", "layer_size": sz})
                called_tools.add("neural_command")
            elif "train on the spiral" in low_in or "train spiral" in low_in:
                await self.registry.execute("neural_command", {"action": "play", "dataset": "spiral"})
                called_tools.add("neural_command")
            elif "use relu" in low_in:
                await self.registry.execute("neural_command", {"action": "set_activation", "activation": "relu"})
                called_tools.add("neural_command")
            elif "use tanh" in low_in:
                await self.registry.execute("neural_command", {"action": "set_activation", "activation": "tanh"})
                called_tools.add("neural_command")
            elif "use sigmoid" in low_in:
                await self.registry.execute("neural_command", {"action": "set_activation", "activation": "sigmoid"})
                called_tools.add("neural_command")
            elif "show gradients" in low_in or "ഗ്രേഡിയന്" in low_in:
                await self.registry.execute("neural_command", {"action": "toggle_gradients"})
                called_tools.add("neural_command")
        if self.state.cancel_generation == cancel_gen and "mail_check_unread" not in called_tools:
            low_in = clean_in.lower()
            if any(k in low_in for k in ("പുതിയ മെയിൽ", "പുതിയ മെയിലുകൾ", "unread email", "check unread mail")):
                await self.registry.execute("mail_check_unread", {})
                called_tools.add("mail_check_unread")
        if self.state.cancel_generation == cancel_gen and "hud_privacy" not in called_tools:
            low_in = clean_in.lower()
            if any(k in low_in for k in ("privacy screen", "privacy mode", "പ്രൈവസി")):
                disable = any(k in low_in for k in ("off", "disable", "നിർത്ത"))
                await self.registry.execute("hud_privacy", {"enabled": not disable})
                called_tools.add("hud_privacy")

        if not full_reply.strip() and self.state.cancel_generation == cancel_gen and called_tools:
            has_ml_in = lang == "ml" or any(0x0D00 <= ord(ch) <= 0x0D7F for ch in clean_in)
            if "youtube_search_play" in called_tools:
                full_reply = "യൂട്യൂബിൽ വീഡിയോ പ്ലേ ചെയ്യുന്നു, അഹ്മദ്." if has_ml_in else "Playing that on YouTube, Ahmad."
            elif "open_app" in called_tools:
                full_reply = "തുറക്കുന്നു, അഹ്മദ്." if has_ml_in else "Opening it now, Ahmad."
            elif "hud_show" in called_tools:
                ml_scene = {
                    "earth": "ഭൂമി",
                    "solar": "സൗരയൂഥം",
                    "core": "കോർ",
                    "world": "മഞ്ഞിന്റെ ലോകം",
                    "math": "ഗണിത ലാബ്",
                    "neural": "ന്യൂറൽ ലാബ്",
                    "mail": "മെയിൽ ഫ്ലോ",
                    "telemetry": "ടെലിമെട്രി",
                    "harness": "ഹാർനസ്",
                }.get(self.state.active_scene, self.state.active_scene)
                full_reply = (
                    f"HUD ഇപ്പോൾ {ml_scene} കാണിക്കുന്നു, അഹ്മദ്."
                    if has_ml_in
                    else f"Displaying the {self.state.active_scene} view on the HUD, Ahmad."
                )
            else:
                full_reply = "പൂർത്തിയായി, അഹ്മദ്." if has_ml_in else "Done, Ahmad."
            if speak:
                await self.tts.speak(full_reply, language="ml" if has_ml_in else "en")

        if full_reply:
            self.memory.add_turn(
                session_id=self.session_id,
                user_text=clean_in,
                assistant_text=full_reply,
                language=lang,
                timings=timings.to_dict(),
            )
        await self.state.broadcast("transcript_done", {"text": full_reply, "timings": timings.to_dict()})

        if self.state.cancel_generation == cancel_gen:
            if not speak:
                await self.state.set_state(AssistantState.FOLLOW_UP, reason="reply_done")
            elif self.state.state == AssistantState.THINKING:
                always_listen = bool(load_config().get("audio", {}).get("always_listen_owner", True))
                await self.state.set_state(
                    AssistantState.LISTENING if always_listen else AssistantState.FOLLOW_UP,
                    reason="turn_recover",
                )

        return {"text": full_reply, "timings": timings.to_dict()}


runtime = OryonRuntime()


@asynccontextmanager
async def lifespan(_: FastAPI):
    runtime._bg_tasks.append(asyncio.create_task(runtime.alerts.start()))
    runtime._bg_tasks.append(asyncio.create_task(runtime.mail_watcher.start()))
    runtime._bg_tasks.append(asyncio.create_task(runtime._rig_stream_loop()))
    if os.environ.get("ORYON_ENABLE_MIC", "0") == "1":
        runtime._bg_tasks.append(asyncio.create_task(runtime.audio.start()))
    else:
        await runtime.state.set_state(AssistantState.SLEEP, reason="ready_no_mic", detail="Ready (text mode; microphone paused)")
    yield
    runtime.alerts.stop()
    runtime.mail_watcher.stop()
    runtime.audio.stop()
    for t in runtime._bg_tasks:
        t.cancel()


app = FastAPI(title="ORYON Core Orchestrator", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8765",
        "http://localhost:8765",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "assistant": "ORYON", "state": runtime.state.state.value}


@app.get("/api/state")
def get_state() -> dict[str, Any]:
    cfg = load_config()
    dev_mode = bool(cfg.get("assistant", {}).get("dev_mode", False))
    hud_cfg = cfg.get("hud", {})
    raw = {
        "assistant": "ORYON",
        "state": runtime.state.state.value,
        "status_detail": runtime.state.status_detail,
        "scene": runtime.state.active_scene,
        "theme": runtime.state.active_theme,
        "language": runtime.state.language_override,
        "privacy_screen": runtime.state.privacy_screen,
        "dev_mode": dev_mode,
        "hud_config": {
            "boot_sequence": bool(hud_cfg.get("boot_sequence", True)),
            "ambient_idle_sec": int(hud_cfg.get("ambient_idle_sec", 90)),
            "ui_sounds": bool(hud_cfg.get("ui_sounds", True)),
            "reduce_motion": bool(hud_cfg.get("reduce_motion", False)),
            "high_contrast": bool(hud_cfg.get("high_contrast", False)),
            "live_captions": bool(hud_cfg.get("live_captions", True)),
            "performance_governor": bool(hud_cfg.get("performance_governor", True)),
        },
        "timings": runtime.state.last_timings.to_dict(),
        "telemetry": get_system_telemetry(),
        "reminders": runtime.memory.list_reminders("pending"),
        "turns": runtime.memory.recent_turns(12),
    }
    return sanitize_ui_payload(raw, dev_mode=dev_mode)


@app.post("/api/chat")
async def chat(req: ChatRequest) -> dict[str, Any]:
    return await runtime.handle_user_turn(
        req.text, language=req.language, speak=req.speak, model_override=req.model
    )


@app.post("/api/confirm/{action_id}")
async def confirm_action(action_id: str, req: ConfirmRequest) -> dict[str, Any]:
    pending = runtime.state.pending_confirmations.get(action_id)
    if not pending:
        raise HTTPException(status_code=404, detail="Pending action not found or expired")
    pending.approved = req.approved
    pending.event.set()
    return {"action_id": action_id, "approved": req.approved}


@app.post("/api/barge_in")
async def barge_in() -> dict[str, Any]:
    gen = await runtime.state.trigger_barge_in(reason="api_barge_in")
    return {"generation": gen}


@app.post("/api/ptt")
async def push_to_talk() -> dict[str, Any]:
    runtime.audio.trigger_push_to_talk()
    return {"ok": True, "state": runtime.state.state.value}


@app.post("/api/kill_switch")
async def kill_switch() -> dict[str, Any]:
    gen = await runtime.state.trigger_kill_switch()
    return {"generation": gen}


@app.post("/api/shutdown")
async def shutdown_all() -> dict[str, Any]:
    """Stop speech/mic and cleanly terminate all ORYON background workers (Core, STT, TTS, Tray)."""
    await runtime.state.trigger_kill_switch()
    runtime.audio.stop()

    def _kill_workers() -> None:
        import subprocess
        import time as _t

        _t.sleep(0.4)
        if os.name == "nt":
            ps = (
                "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { "
                "$_.CommandLine -match 'indicf5_worker|qwen3_worker|stt_worker|oryon_tray|core\\.app:app' } | "
                "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
            )
            subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps])
        os._exit(0)

    import threading
    threading.Thread(target=_kill_workers, daemon=True).start()
    return {"ok": True, "status": "shutting_down"}


@app.get("/api/files")
def list_files(q: str = "") -> list[dict[str, Any]]:
    return search_user_files(q or ".", max_results=20)


@app.get("/api/aliases")
def get_aliases() -> list[dict[str, Any]]:
    return runtime.memory.list_aliases()


@app.post("/api/aliases")
def add_alias(req: AliasRequest) -> dict[str, Any]:
    runtime.memory.add_alias(req.kind, req.alias, req.target, req.language)
    return {"ok": True}


@app.get("/api/reminders")
def get_reminders() -> list[dict[str, Any]]:
    return runtime.memory.list_reminders()


@app.get("/api/harness/memory")
def get_harness_memory() -> dict[str, Any]:
    dev_mode = _is_dev_mode()
    raw = {
        "harness_memory": runtime.memory.get_harness_memory(),
        "draft_memory": runtime.memory.list_drafts(limit=30),
        "audit_log": runtime.memory.list_audit(limit=30),
    }
    return sanitize_ui_payload(raw, dev_mode=dev_mode)


@app.post("/api/harness/memory")
def add_harness_memory(req: HarnessNoteRequest) -> dict[str, Any]:
    runtime.memory.put_harness_memory(req.namespace, req.mem_key, req.content)
    return {"ok": True}


@app.post("/api/harness/compare")
async def compare_models(req: CompareRequest) -> dict[str, Any]:
    llm_cfg = load_config().get("llm", {})
    models = req.models or [llm_cfg.get("model", "gemma4:e4b"), llm_cfg.get("fallback_model", "gemma4:e2b")]
    candidates = [
        (m, (lambda mdl=m: runtime.llm.complete_once(req.prompt, model_override=mdl)))
        for m in models
    ]
    res = await runtime.harness.compare_candidates(req.prompt, candidates)
    safe_res = sanitize_ui_payload(res, dev_mode=_is_dev_mode())
    await runtime.state.broadcast("harness_compare", safe_res)
    return safe_res


@app.get("/api/vision/wasm/{filename:path}")
def vision_wasm_asset(filename: str) -> FileResponse:
    wasm_dir = (ROOT_DIR / "hud" / "node_modules" / "@mediapipe" / "tasks-vision" / "wasm").resolve()
    target = (wasm_dir / filename).resolve()
    if not str(target).startswith(str(wasm_dir)) or not target.is_file():
        raise HTTPException(status_code=404, detail="Vision runtime asset not found")
    media_type = "application/wasm" if target.suffix == ".wasm" else "application/javascript"
    return FileResponse(target, media_type=media_type)


@app.get("/api/vision/task/{kind}")
def vision_task_asset(kind: str) -> FileResponse:
    import urllib.request

    urls = {
        "hand": "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task",
        "face": "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
    }
    if kind not in urls:
        raise HTTPException(status_code=404, detail="Unknown vision task asset")
    cache_dir = ROOT_DIR / "data" / "vision_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / f"{kind}_landmarker.task"
    if not target.exists():
        urllib.request.urlretrieve(urls[kind], target)
    return FileResponse(target, media_type="application/octet-stream")


@app.get("/api/memory/export")
def export_memory() -> dict[str, Any]:
    return runtime.memory.export_all()


@app.delete("/api/memory")
def delete_memory() -> dict[str, Any]:
    runtime.memory.delete_all()
    return {"ok": True}


@app.post("/api/neural/export")
def export_neural_pytorch_script(payload: dict[str, Any]) -> PlainTextResponse:
    """Export the active Neural Lab DAG MLP as a standalone runnable PyTorch script."""
    net_json = payload.get("network") or payload
    dataset_id = str(payload.get("datasetId", "xor"))
    script = generate_pytorch_script(net_json, dataset_id=dataset_id)
    return PlainTextResponse(
        script,
        media_type="text/x-python",
        headers={"Content-Disposition": 'attachment; filename="oryon_neural_model.py"'},
    )


@app.post("/api/neural/train_python")
def train_neural_python_bridge(payload: dict[str, Any]) -> dict[str, Any]:
    """Run CPU-safe PyTorch training parity steps on serialized Neural Lab weights."""
    net_json = payload.get("network")
    inputs = payload.get("inputs") or []
    targets = payload.get("targets") or []
    steps = int(payload.get("steps", 10))
    if not net_json or not inputs or not targets:
        raise HTTPException(status_code=400, detail="network, inputs, and targets are required")
    return train_python_steps(net_json, inputs, targets, steps=steps)


@app.post("/api/neural/explain")
async def explain_neural_state(payload: dict[str, Any]) -> dict[str, Any]:
    """Generate a strictly grounded explanation from exact serialized Neural Lab telemetry."""
    metrics = payload.get("metrics") or payload
    language = str(payload.get("language", runtime.state.language_override or "en"))
    prompt = build_grounded_explain_prompt(metrics, language=language)
    dev_mode = _is_dev_mode()
    try:
        raw = await runtime.llm.complete_isolated_no_tools(GROUNDED_EXPLAIN_SYSTEM_PROMPT, prompt)
        return {"ok": True, "explanation": sanitize_ui_text(raw.strip(), dev_mode=dev_mode)}
    except Exception:
        # Offline grounded deterministic summary built strictly from provided numbers
        acc_pct = float(metrics.get("accuracy", 0.0)) * 100.0
        loss_v = float(metrics.get("loss", 0.0))
        gn = float(metrics.get("gradNorm", 0.0))
        step_n = int(metrics.get("step", 0))
        layers = metrics.get("layers", [])
        grad_note = (
            "Gradients are near zero, suggesting saturation or convergence."
            if gn < 0.005
            else "Gradient magnitude is active and updating parameters."
        )
        fallback = (
            f"At step {step_n} across layers {layers}, loss is {loss_v:.4f} with {acc_pct:.1f}% accuracy "
            f"and gradient L2 norm {gn:.4f}. {grad_note}"
        )
        return {"ok": True, "explanation": sanitize_ui_text(fallback, dev_mode=dev_mode), "offline_fallback": True}


@app.get("/api/mail/status")
def mail_status() -> dict[str, Any]:
    dev_mode = _is_dev_mode()
    cfg = load_config().get("mail", {})
    raw = {
        "auth": auth_status(),
        "mode": cfg.get("mode", "drafts"),
        "paused": runtime.mail_pipeline.paused,
        "needs_reauth": runtime.mail_watcher.needs_reauth,
        "pending_auto_sends": list(runtime.mail_pipeline.pending_auto_meta.values()),
        "rules": load_mail_rules(),
        "events": runtime.memory.list_mail_events(limit=40),
    }
    return sanitize_ui_payload(raw, dev_mode=dev_mode)


@app.post("/api/mail/poll")
async def mail_poll_now() -> dict[str, Any]:
    return await runtime.mail_watcher.poll_once()


@app.post("/api/mail/cancel")
async def mail_cancel_auto(action_id: str | None = None) -> dict[str, Any]:
    return await runtime.mail_pipeline.cancel_auto_send(action_id)


@app.post("/api/mail/pause")
def mail_set_pause(paused: bool = True) -> dict[str, Any]:
    runtime.mail_pipeline.paused = paused
    return {"paused": runtime.mail_pipeline.paused}


@app.post("/api/mail/rules/rewire")
async def mail_rewire_rule(payload: dict[str, Any]) -> dict[str, Any]:
    """Tier-2 gated update of category autonomy level in mail_rules.yaml."""
    category = str(payload.get("category", "")).strip().lower()
    level = str(payload.get("level", "")).strip().upper()
    if not category or level not in ("L0", "L1", "L2", "L3", "L4"):
        raise HTTPException(status_code=400, detail="Valid category and autonomy level (L0-L4) required")

    async def _apply() -> dict[str, Any]:
        rules = load_mail_rules()
        cats = dict(rules.get("category_levels") or {})
        old_level = cats.get(category, rules.get("default_level", "L2"))
        cats[category] = level
        rules["category_levels"] = cats
        save_mail_rules(rules)
        await runtime.state.broadcast("mail_rules_updated", {"category": category, "old_level": old_level, "new_level": level})
        return {"ok": True, "category": category, "old_level": old_level, "new_level": level}

    # Require Tier 2 confirmation unless confirmed directly via UI modal
    return await _apply() if payload.get("confirmed") else {"requires_confirm": True, "category": category, "level": level}


@app.post("/api/mail/triage/train")
def mail_triage_train(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Train the local advisory Triage Net on owner feedback stored in SQLite/payload."""
    data = payload or {}
    examples = data.get("examples")
    if not examples:
        raw_fb = runtime.memory.get_mail_kv("triage_examples", "[]")
        examples = json.loads(raw_fb or "[]")
        if not examples:
            # Bootstrap examples cleanly from local defaults so dry training is immediately testable
            examples = [
                {
                    "message": {
                        "from_addr": "team@company.example",
                        "subject": "Quick sync tomorrow?",
                        "body_clean": "Are you free at 10am?",
                        "auth_results": "pass",
                    },
                    "labels": {"meeting_ack": True, "personal": True},
                },
                {
                    "message": {
                        "from_addr": "digest@news.example",
                        "subject": "Monthly digest",
                        "body_clean": "Click to unsubscribe",
                        "list_unsubscribe": "<mailto:unsub@news.example>",
                        "auth_results": "pass",
                    },
                    "labels": {"newsletter": True},
                },
            ]
    res = runtime.triage_net.train_examples(examples, epochs=int(data.get("epochs", 12)))
    runtime.memory.set_mail_kv("triage_weights", json.dumps(runtime.triage_net.to_state_dict()))
    return res


@app.post("/api/mail/triage/predict")
def mail_triage_predict(payload: dict[str, Any]) -> dict[str, Any]:
    return runtime.triage_net.predict(payload)


@app.get("/api/mail/triage/export_neural")
def mail_triage_export_neural() -> dict[str, Any]:
    """Export Triage Net weights in Neural Lab JSON schema for live 3D inspection."""
    return runtime.triage_net.to_neural_lab_json()


@app.get("/api/audit/today")
def audit_today() -> dict[str, Any]:
    """Return a chronological summary of ORYON actions, turns, and mail events."""
    dev_mode = _is_dev_mode()
    cfg = load_config().get("extras", {})
    if not cfg.get("audit_timeline", True):
        return {"enabled": False, "items": []}
    mail_evs = runtime.memory.list_mail_events(limit=25)
    raw_turns = runtime.memory.export_all().get("turns", [])[-15:]
    timeline = [
        {"kind": "mail", "ts": e.get("ts"), "title": f"[{e.get('stage')}] {e.get('level')}", "detail": e.get("subject") or e.get("detail") or ""}
        for e in mail_evs
    ] + [
        {"kind": "chat", "ts": t.get("ts"), "title": "Owner -> ORYON", "detail": str(t.get("user_text", ""))[:120]}
        for t in raw_turns
    ]
    timeline.sort(key=lambda x: str(x.get("ts") or ""), reverse=True)
    return sanitize_ui_payload({"enabled": True, "items": timeline[:30]}, dev_mode=dev_mode)


@app.get("/api/notes/quick")
def list_quick_notes() -> dict[str, Any]:
    notes = [n for n in runtime.memory.get_harness_memory("quick_notes")]
    return sanitize_ui_payload({"notes": notes[:20]}, dev_mode=_is_dev_mode())


@app.post("/api/notes/quick")
def add_quick_note(payload: dict[str, Any]) -> dict[str, Any]:
    text = str(payload.get("text", "")).strip()
    if not text:
        raise HTTPException(status_code=400, detail="Note text is required")
    key = f"note_{int(time.time())}_{uuid.uuid4().hex[:4]}"
    runtime.memory.put_harness_memory("quick_notes", key, text)
    return {"ok": True, "mem_key": key, "content": nfc(text)}


@app.get("/api/health/doctor")
def health_doctor_summary() -> dict[str, Any]:
    """Quick non-blocking health snapshot + plain-English startup errors for HUD Health Check panel."""
    import httpx

    tel = get_system_telemetry()
    auth = auth_status()
    cfg = load_config()
    net = cfg.get("network", {})
    host = net.get("host", "127.0.0.1")
    services: list[dict[str, Any]] = []
    errors: list[str] = []

    for svc_name, port, path, desc in (
        ("stt", int(net.get("stt_port", 8773)), "/health", "Speech-to-text worker (microphone understanding)"),
        ("tts_indic", int(net.get("tts_indic_port", 8771)), "/health", "Malayalam voice clone worker (IndicF5 CUDA)"),
        ("ollama", 11434, "/api/tags", "Local AI model server (Ollama)"),
    ):
        try:
            r = httpx.get(f"http://{host}:{port}{path}", timeout=0.6)
            ok = r.status_code == 200
            detail = r.json() if ok else {}
            services.append({"name": svc_name, "port": port, "ok": ok, "detail": detail})
            if not ok:
                errors.append(f"{desc} returned HTTP {r.status_code}.")
        except Exception:
            services.append({"name": svc_name, "port": port, "ok": False, "detail": {}})
            errors.append(f"{desc} is not running yet on port {port}.")

    gpu_pref_pinned = False
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\DirectX\UserGpuPreferences") as k:
                val, _ = winreg.QueryValueEx(k, r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
                gpu_pref_pinned = "GpuPreference=2" in str(val)
        except OSError:
            gpu_pref_pinned = False
    if not gpu_pref_pinned:
        errors.append("Edge WebGL is not pinned to the dedicated NVIDIA GPU (may use Intel graphics).")

    startup_log = ROOT_DIR / "data" / "startup.log"
    log_tail = startup_log.read_text(encoding="utf-8", errors="replace").splitlines()[-12:] if startup_log.exists() else []
    stt_ok = any(s["name"] == "stt" and s["ok"] for s in services)

    raw = {
        "ok": True,
        "state": runtime.state.state.value,
        "status_detail": runtime.state.status_detail,
        "ready_to_listen": bool(stt_ok),
        "scene": runtime.state.active_scene,
        "mail_auth_ready": bool(auth.get("has_token")),
        "mail_mode": cfg.get("mail", {}).get("mode", "drafts"),
        "mail_paused": runtime.mail_pipeline.paused,
        "cpu_percent": tel.get("cpu_percent"),
        "ram_percent": tel.get("ram_percent"),
        "ram_free_gb": round(float(tel.get("ram_total_gb", 0)) - float(tel.get("ram_used_gb", 0)), 2),
        "gpu_available": bool((tel.get("gpu") or {}).get("available")),
        "gpu_preference_pinned": gpu_pref_pinned,
        "battery_percent": (tel.get("battery") or {}).get("percent"),
        "services": services,
        "errors": errors,
        "startup_log_tail": log_tail,
    }
    return sanitize_ui_payload(raw, dev_mode=_is_dev_mode())


@app.post("/api/digest/morning")
async def trigger_morning_digest() -> dict[str, Any]:
    mail_evs = runtime.memory.list_mail_events(limit=10)
    notes = runtime.memory.get_harness_memory("quick_notes")
    msg = f"Digest ready: {len(mail_evs)} recent mail events and {len(notes)} saved quick notes."
    await runtime.state.broadcast("alert", {"level": "info", "title": "MORNING DIGEST", "message": msg})
    return {"ok": True, "summary": msg}


@app.get("/api/voice/owner-lock")
def get_owner_voice_lock() -> dict[str, Any]:
    from audio.speaker_verify import ACOUSTIC_PRINT_PATH, NEURAL_EMB_PATH

    cfg = load_config()
    aud = cfg.get("audio", {})
    return {
        "owner_only_voice": bool(aud.get("owner_only_voice", False)),
        "owner_name": str(cfg.get("assistant", {}).get("owner_name", "Ahmad")),
        "neural_threshold": float(aud.get("owner_neural_threshold", 0.955)),
        "acoustic_threshold": float(aud.get("owner_acoustic_threshold", 0.85)),
        "neural_enrolled": NEURAL_EMB_PATH.exists(),
        "acoustic_enrolled": ACOUSTIC_PRINT_PATH.exists(),
    }


@app.post("/api/voice/owner-lock")
def set_owner_voice_lock(payload: dict[str, Any]) -> dict[str, Any]:
    import yaml

    enabled = bool(payload.get("enabled", True))
    cfg_path = ROOT_DIR / "config.yaml"
    cfg = load_config()
    cfg.setdefault("audio", {})["owner_only_voice"] = enabled
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return get_owner_voice_lock()


@app.get("/api/world/rig")
def get_world_rig() -> dict[str, Any]:
    return get_world_engine().get_rig()


@app.get("/api/world/state")
def get_world_state(altitude: float = 0.0, include_snow: bool = False) -> dict[str, Any]:
    eng = get_world_engine()
    ast = runtime.state.state
    speaking = ast == AssistantState.SPEAKING
    user_speaking = ast in (AssistantState.LISTENING, AssistantState.FOLLOW_UP) and runtime.state.audio_level > 0.03
    thinking = ast == AssistantState.THINKING
    st = eng.step(audio_level=runtime.state.audio_level, is_speaking=speaking, altitude=altitude)
    st["assistant_state"] = ast.value
    st["speaking"] = speaking
    st["user_speaking"] = user_speaking
    st["thinking"] = thinking
    st["audio_level"] = round(float(runtime.state.audio_level), 4)
    st["scene"] = runtime.state.active_scene
    if include_snow:
        st["snow"] = eng.get_snow_sample(160)
    return st


@app.post("/api/world/action")
async def world_action(payload: dict[str, Any]) -> dict[str, Any]:
    eng = get_world_engine()
    portal = str(payload.get("portal", "")).strip().lower()
    execute = bool(payload.get("execute", False))
    if portal:
        st = eng.set_portal(portal)
        await runtime.state.broadcast("character_action", {"action": "launch_portal", "portal": portal, "world": st})
        if execute:
            try:
                if portal == "youtube":
                    await runtime.registry.execute("open_app", {"app_name": "youtube"})
                elif portal == "mail":
                    await runtime.registry.execute("open_app", {"app_name": "gmail"})
                elif portal == "whatsapp":
                    await runtime.registry.execute("whatsapp_open", {})
                elif portal == "games":
                    await runtime.registry.execute("open_app", {"app_name": "explorer"})
                elif portal == "automation":
                    await runtime.registry.execute("open_app", {"app_name": "settings"})
            except Exception as exc:
                st["execute_error"] = str(exc)
        return st
    x = float(payload.get("x", 0.0))
    y = float(payload.get("y", 0.0))
    z = float(payload.get("z", 1.3))
    mode = int(payload.get("mode", 1))
    st = eng.set_target(x, y, z, mode=mode, reach_sec=float(payload.get("reach_sec", 0.0)))
    return st


@app.get("/api/d3d/catalog")
def get_d3d_catalog() -> dict[str, Any]:
    d3d_root = Path(r"D:\3d")
    opt_root = ROOT_DIR / "hud" / "dist" / "models" / "d3d"
    if not opt_root.is_dir():
        opt_root = ROOT_DIR / "hud" / "public" / "models" / "d3d"
    optimized = []
    if opt_root.is_dir():
        for p in sorted(opt_root.glob("*.glb")):
            optimized.append({"name": p.name, "url": f"/models/d3d/{p.name}", "mb": round(p.stat().st_size / 1e6, 2)})
    library = []
    if d3d_root.is_dir():
        for p in sorted(d3d_root.glob("*.glb")):
            library.append({"name": p.name, "url": f"/d3d/{p.name}", "mb": round(p.stat().st_size / 1e6, 2)})
    return {"optimized_count": len(optimized), "optimized": optimized, "library_count": len(library), "library": library}


@app.post("/api/world/interact")
async def world_interact(payload: dict[str, Any]) -> dict[str, Any]:
    action = str(payload.get("action", "")).strip().lower()
    msg: dict[str, Any] = {"action": action}
    if "open" in payload:
        msg["open"] = bool(payload["open"])
    if "enabled" in payload:
        msg["enabled"] = bool(payload["enabled"])
    if "planet" in payload:
        msg["planet"] = str(payload["planet"]).lower()
    if "auto_return" in payload:
        msg["auto_return"] = bool(payload["auto_return"])
    if "mode" in payload:
        msg["mode"] = str(payload["mode"]).lower()
    if "target" in payload:
        msg["target"] = str(payload["target"])
    await runtime.state.broadcast("world_interact", msg)
    return {"ok": True, **msg}


@app.get("/api/mail/setup-guide")
def mail_setup_guide() -> dict[str, Any]:
    cfg = load_config().get("mail", {})
    sec_path = Path(str(cfg.get("client_secrets_path", "data/mail/client_secret.json")))
    if not sec_path.is_absolute():
        sec_path = ROOT_DIR / sec_path
    st = auth_status()
    return {
        "has_client_secret": sec_path.exists(),
        "client_secret_path": str(sec_path),
        "has_token": bool(st.get("has_token")),
        "owner_email": st.get("email", ""),
        "enabled": bool(cfg.get("enabled", False)),
        "steps": [
            "1. Create Desktop App OAuth credentials in your cloud console with Mail read/compose scopes.",
            f"2. Save downloaded JSON file to: {sec_path}",
            "3. Run: .\\.venvs\\core\\Scripts\\python.exe core\\cli.py mail auth",
            "4. Set mail.enabled: true in config.yaml for 45s auto-polling + voice alerts.",
        ],
    }


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    runtime._ws_clients.add(ws)
    await ws.send_text(json.dumps({"type": "hello", **get_state()}, ensure_ascii=False))
    try:
        while True:
            raw = await ws.receive_text()
            msg = json.loads(raw)
            mtype = msg.get("type")
            if mtype == "chat":
                # Cancel any previous overlapping turn before starting the new one so voices never conflict
                await runtime.state.trigger_barge_in(reason="new_chat_turn")
                asyncio.create_task(
                    runtime.handle_user_turn(
                        msg.get("text", ""),
                        language=msg.get("language", "auto"),
                        speak=bool(msg.get("speak", True)),
                    )
                )
            elif mtype == "set_theme":
                th = str(msg.get("theme", "FROST")).upper()
                if th in ("FROST", "POLAR_NIGHT", "FORGE", "VIRIDIAN", "CRIMSON", "CONTRAST"):
                    runtime.state.active_theme = th
                    runtime.memory.set_pref("theme", th)
                    await runtime.state.broadcast("hud_theme", {"theme": th})
            elif mtype == "set_privacy":
                enabled = bool(msg.get("enabled", True))
                runtime.state.privacy_screen = enabled
                await runtime.state.broadcast("privacy_screen", {"enabled": enabled})
            elif mtype == "set_scene":
                sc = str(msg.get("scene", "world")).lower()
                runtime.state.active_scene = sc
                await runtime.state.broadcast("hud_scene", {"scene": sc, "target": msg.get("target", "")})
            elif mtype == "world_grab":
                x = float(msg.get("x", 0.0))
                y = float(msg.get("y", 0.0))
                z = float(msg.get("z", 1.3))
                active = bool(msg.get("active", True))
                get_world_engine().set_target(x, y, z, mode=5 if active else 0, reach_sec=0.0)
            elif mtype == "world_look":
                runtime._look_x = max(-1.0, min(1.0, float(msg.get("x", 0.0))))
                runtime._look_y = max(-1.0, min(1.0, float(msg.get("y", 0.0))))
                if "altitude" in msg:
                    runtime._world_alt = max(0.0, min(1.0, float(msg.get("altitude", 0.0))))
            elif mtype == "set_language":
                lang = str(msg.get("language", "auto")).lower()
                if lang in ("auto", "ml", "en"):
                    runtime.state.language_override = lang
                    runtime.memory.set_pref("language", lang)
                    await runtime.state.broadcast("language", {"language": lang})
            elif mtype == "emergency_stop":
                await runtime.state.trigger_barge_in(reason="hud_stop_gesture")
            elif mtype == "confirm_latest":
                approved = bool(msg.get("approved", True))
                for conf in list(runtime.state.pending_confirmations.values()):
                    conf.approved = approved
                    conf.event.set()
            elif mtype == "confirm_action":
                aid = msg.get("action_id")
                conf = runtime.state.pending_confirmations.get(aid)
                if conf:
                    conf.approved = bool(msg.get("approved", False))
                    conf.event.set()
    except (WebSocketDisconnect, Exception):
        pass
    finally:
        runtime._ws_clients.discard(ws)
        if not runtime._ws_clients:
            # Immediately silence speech & pause eavesdropping when the ORYON window closes!
            await runtime.state.trigger_barge_in(reason="hud_closed")


# Serve pre-built production HUD directly from Core (:8765) for zero proxy lag & zero Vite overhead
_HUD_DIST = ROOT_DIR / "hud" / "dist"
if (_HUD_DIST / "index.html").is_file():
    if (_HUD_DIST / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=str(_HUD_DIST / "assets")), name="hud_assets")
    if (_HUD_DIST / "models").is_dir():
        app.mount("/models", StaticFiles(directory=str(_HUD_DIST / "models")), name="hud_models")
if Path(r"D:\3d").is_dir():
    app.mount("/d3d", StaticFiles(directory=r"D:\3d"), name="d3d_library")

    @app.get("/", include_in_schema=False)
    def serve_hud_root() -> FileResponse:
        return FileResponse(_HUD_DIST / "index.html")

    @app.get("/oryon.ico", include_in_schema=False)
    def serve_hud_icon() -> FileResponse:
        ico = _HUD_DIST / "oryon.ico"
        if ico.is_file():
            return FileResponse(ico, media_type="image/x-icon")
        raise HTTPException(status_code=404, detail="Icon not found")


if __name__ == "__main__":
    import uvicorn

    cfg = load_config().get("network", {})
    uvicorn.run(app, host=cfg.get("host", "127.0.0.1"), port=int(cfg.get("core_port", 8765)))
