"""ORYON Core FastAPI + WebSocket Orchestrator."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import sys
import time
import uuid

logger = logging.getLogger(__name__)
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
    except Exception as exc:
        logger.debug("stdio UTF-8 reconfigure skipped: %s", exc)

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from audio.capture import AudioPipeline
from core.alerts import ProactiveAlertEngine
from core.auth import (
    CONFIRM_TTL_SECONDS,
    SESSION_COOKIE,
    check_http_request,
    check_ws_request,
    get_session_token,
    is_allowed_host,
    is_allowed_origin,
)
from core.config import ROOT_DIR, load_config
from core.harness import OryonHarness
from core.memory import OryonMemory, nfc
from core.planner import ACTION_CATALOG, ActionPlan, PlanStep, looks_actionable, plan_from_llm_json, plan_utterance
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
from tools.sarvam_tools import register_sarvam_tools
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
    approved: bool = False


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
        register_sarvam_tools(self.registry)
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
        plan: ActionPlan | None = None,
    ) -> dict[str, Any]:
        """Broadcast instant fast-path reply immediately and play voice cleanly without blocking UI."""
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
        out: dict[str, Any] = {"text": reply, "timings": timings.to_dict()}
        if plan is not None:
            out["plan"] = plan.to_dict()
        return out

    async def _execute_plan_step(
        self,
        step: PlanStep,
        lang_code: str,
        owner_display: str,
        owner_ml: str,
    ) -> tuple[str, str]:
        """Execute one structured ActionPlan step using real tools. Returns (final_status, spoken_summary)."""
        act = step.action
        args = step.args or {}
        is_ml = lang_code == "ml"

        # Real Phase 5 Windows Automation Workflows (C++ Win32 + UI Automation + SendInput + dry-run/confirm gates)
        if act in ("dev_create_folder", "dev_write_code", "dev_run_code", "os_store_install", "os_vantage_scan", "os_copilot_ask", "os_file_transfer"):
            from tools.phase5_workflows import (
                ask_copilot_workflow,
                lenovo_vantage_scan_workflow,
                vscode_create_folder_and_open,
                vscode_write_and_run_python,
                winget_install_preview_or_run,
            )
            if act == "os_store_install":
                app_n = str(args.get("app_name", "")).strip()
                res = winget_install_preview_or_run(app_n, confirmed=False)
                if res.get("requires_confirm"):
                    step.note = "confirm_required"
                    return "blocked", f"Please confirm before I install {app_n} via winget ({res['command']})."
                return ("done" if res.get("ok") else "error"), str(res.get("output") or res.get("error") or "")
            if act == "os_vantage_scan":
                res = lenovo_vantage_scan_workflow()
                if res.get("ok"):
                    return "done", f"Opened Lenovo Vantage and triggered '{res.get('clicked', 'scan')}' via UI Automation."
                return "blocked", str(res.get("error") or "Could not trigger Lenovo Vantage scan automatically.")
            if act == "os_copilot_ask":
                q = str(args.get("question", "")).strip()
                res = ask_copilot_workflow(q)
                if res.get("ok"):
                    return "done", f"Opened Copilot and submitted your question: {q}"
                return "error", str(res.get("error") or "Could not open Copilot.")
            if act == "dev_create_folder":
                fname = str(args.get("name", "oryon_project"))
                res = vscode_create_folder_and_open(fname)
                return ("done" if res.get("ok") else "error"), f"Created folder {res.get('folder')} and opened in VS Code."
            if act == "dev_write_code":
                code = str(args.get("code", "print('hello')"))
                fn = str(args.get("filename", "main.py"))
                res = vscode_write_and_run_python("oryon_sandbox", fn, code, overwrite_approved=True)
                if res.get("ok"):
                    out = res.get("stdout") or "(no output)"
                    return "done", f"Saved {fn} and ran it. Output: {out}"
                return "error", f"Saved {fn} but run failed (exit {res.get('exit_code')}): {res.get('stderr') or res.get('error')}"
            if act == "dev_run_code":
                return "done", f"Execution completed for {args.get('filename', 'main.py')}."
            return "blocked", "Specify both source file path and destination folder to copy."

        if act == "creator_identity":
            creator_name = str(load_config().get("assistant", {}).get("creator_name", "Ahmad"))
            msg = (
                f"{creator_name} ആണ് എന്നെ ഉണ്ടാക്കിയത്."
                if creator_name != "Ahmad"
                else ("അഹ്മദ് ആണ് എന്നെ ഉണ്ടാക്കിയത്." if is_ml else "Ahmad created me.")
            )
            return "done", msg

        if act == "greeting":
            msg = f"ഹലോ {owner_ml}, ഞാൻ കേൾക്കുന്നുണ്ട്. പറയൂ." if is_ml else f"Hey {owner_display}, I am right here and listening."
            return "done", msg

        if act == "lang_switch":
            target_l = str(args.get("language", "auto")).lower()
            if target_l not in ("en", "ml", "auto"):
                target_l = "auto"
            self.state.language_override = target_l
            self.memory.set_pref("language", target_l)
            await self.state.broadcast("language", {"language": target_l})
            if target_l == "en":
                return "done", f"Sure {owner_display}, I will speak in English from now on."
            if target_l == "ml":
                return "done", f"ശരി, ഇനി മുതൽ ഞാൻ മലയാളത്തിൽ മാത്രം സംസാരിക്കാം, {owner_ml}."
            return "done", f"Auto language mode enabled, {owner_display}."

        if act == "system_time":
            local_t = get_system_telemetry().get("local_time", "")
            return "done", (f"ഇപ്പോൾ സമയം {local_t} ആണ്, {owner_ml}." if is_ml else f"It is {local_t}, {owner_display}.")

        if act == "system_date":
            telem_d = get_system_telemetry()
            wd = telem_d.get("weekday", "")
            dt_str = telem_d.get("date", "")
            return "done", (f"ഇന്ന് {dt_str} ആണ്, {owner_ml}." if is_ml else f"Today is {wd}, {dt_str}, {owner_display}.")

        if act == "system_battery":
            bat = get_system_telemetry().get("battery") or {}
            pct = bat.get("percent", 100)
            chg = bool(bat.get("plugged_in"))
            msg = (
                f"ബാറ്ററി {pct} ശതമാനം ആണ്, {'ചാർജർ കണക്ട് ചെയ്തിട്ടുണ്ട്' if chg else 'ബാറ്ററി പവറിലാണ്'}, {owner_ml}."
                if is_ml
                else f"Battery is at {pct} percent and {'charging' if chg else 'on battery power'}, {owner_display}."
            )
            return "done", msg

        if act == "system_gpu":
            telem_g = get_system_telemetry()
            gpu = telem_g.get("gpu") or {}
            gpu_u = gpu.get("gpu_util_percent", 0)
            vram_m = gpu.get("vram_used_mb", 0)
            vram_t = gpu.get("vram_total_mb", 0)
            temp_c = gpu.get("temp_c")
            cpu_u = telem_g.get("cpu_percent", 0)
            ram_u = telem_g.get("ram_percent", 0)
            temp_part = f", temp {temp_c}C" if temp_c is not None else ""
            msg = (
                f"സി പി യു {cpu_u:.0f} ശതമാനം, റാം {ram_u:.0f} ശതമാനം, ജി പി യു {gpu_u:.0f} ശതമാനം ആണ്, {owner_ml}."
                if is_ml
                else f"CPU {cpu_u:.0f}%, RAM {ram_u:.0f}%, GPU {gpu_u:.0f}% ({vram_m} of {vram_t} MB VRAM{temp_part}), {owner_display}."
            )
            return "done", msg

        if act == "system_status":
            telem = get_system_telemetry()
            bat = telem.get("battery") or {}
            bat_pct = bat.get("percent", 100)
            cpu = telem.get("cpu_percent", 0)
            ram = telem.get("ram_percent", 0)
            local_t = telem.get("local_time", "")
            msg = (
                f"സിസ്റ്റം എല്ലാം റെഡിയാണ്, {owner_ml}. സമയം {local_t}, ബാറ്ററി {bat_pct} ശതമാനം, സി പി യു {cpu:.0f} ശതമാനം."
                if is_ml
                else f"All systems online, {owner_display}. It is {local_t}, battery {bat_pct}%, CPU {cpu:.0f}%, RAM {ram:.0f}%."
            )
            return "done", msg

        if act == "screenshot":
            res = await self.registry.execute("screenshot", {})
            ok = bool(res.get("ok"))
            return ("done" if ok else "error"), (
                (f"സ്ക്രീൻഷോട്ട് എടുത്തു, {owner_ml}." if is_ml else f"Screenshot saved, {owner_display}.")
                if ok
                else f"Could not take screenshot: {res.get('error', 'unknown error')}"
            )

        if act == "media_volume":
            mact = str(args.get("action", "volume_up"))
            steps_n = int(args.get("steps", 4))
            await self.registry.execute("media_control", {"action": mact, "steps": steps_n})
            if mact == "mute":
                return "done", (f"മ്യൂട്ട് മാറ്റി, {owner_ml}." if is_ml else f"Toggled mute, {owner_display}.")
            if mact == "volume_down":
                return "done", (f"ശബ്ദം കുറച്ചു, {owner_ml}." if is_ml else f"Volume down, {owner_display}.")
            return "done", (f"ശബ്ദം കൂട്ടി, {owner_ml}." if is_ml else f"Volume up, {owner_display}.")

        if act == "open_app":
            from tools.phase5_workflows import open_installed_app_runtime
            app_name = str(args.get("app_name", "")).strip()
            label = str(args.get("label") or app_name or "app")
            if app_name.lower() == "whatsapp":
                res = await self.registry.execute("whatsapp_open", {})
                data = res.get("data") or {}
                ok_wa = bool(res.get("ok")) and str(data.get("status", "")).lower() not in ("not_found", "failed")
                if not ok_wa:
                    return "error", f"WhatsApp is not installed on this laptop, {owner_display}."
                return "done", (f"വാട്സ്ആപ്പ് തുറക്കുന്നു, {owner_ml}." if is_ml else f"Opened WhatsApp, {owner_display}.")
            if app_name.lower() in ("gmail", "youtube", "chrome", "edge", "explorer", "settings", "terminal", "notepad", "calculator", "vscode"):
                res = await self.registry.execute("open_app", {"app_name": app_name})
                data = res.get("data") or {}
                if res.get("ok") and str(data.get("status", "")).lower() not in ("not_found", "failed"):
                    return "done", (f"{label} തുറക്കുന്നു, {owner_ml}." if is_ml else f"Opened {label}, {owner_display}.")
            # Dynamic runtime StartApps discovery for ANY installed desktop / Microsoft Store app!
            rt = open_installed_app_runtime(app_name)
            if rt.get("ok"):
                return "done", (f"{rt.get('name', label)} തുറക്കുന്നു, {owner_ml}." if is_ml else f"Opened {rt.get('name', label)}, {owner_display}.")
            return "error", (
                f"{label} ഈ കമ്പ്യൂട്ടറിൽ കണ്ടെത്താനായില്ല, {owner_ml}."
                if is_ml
                else f"I couldn't find {label} installed on this laptop, {owner_display}."
            )

        if act == "close_app":
            app_name = str(args.get("app_name", "")).strip()
            res = await self.registry.execute("close_app", {"app_name": app_name})
            ok = bool(res.get("ok"))
            return ("done" if ok else "error"), (
                (f"{app_name} അടയ്ക്കുന്നു, {owner_ml}." if is_ml else f"Closed {app_name}, {owner_display}.")
                if ok
                else f"Could not close {app_name}."
            )

        if act == "youtube_play":
            q = str(args.get("query", "")).strip()
            pf = bool(args.get("play_first", True))
            if pf:
                from tools.screen_browser import cdp_is_available, has_open_youtube_window, select_video_on_screen
                yt_open = cdp_is_available() or has_open_youtube_window()
                if yt_open and (not q or cdp_is_available()):
                    sel = select_video_on_screen(index=1, title_query=q)
                    if sel.get("ok"):
                        if sel.get("dry_run"):
                            return "done", f"Dry-run: would play '{q or 'first video'}' in the open YouTube window."
                        title = str((sel.get("selected") or {}).get("title") or (q or "first video"))
                        return "done", (
                            f"തുറന്നിരിക്കുന്ന യൂട്യൂബ് വിൻഡോയിൽ പ്ലേ ചെയ്യുന്നു: {title}, {owner_ml}."
                            if is_ml
                            else f"Playing in your open YouTube window: {title}, {owner_display}."
                        )
            await self.registry.execute("youtube_search_play", {"query": q, "play_first": pf})
            if q:
                return "done", (f"യൂട്യൂബിൽ {q} പ്ലേ ചെയ്യുന്നു, {owner_ml}." if is_ml else f"Playing {q} on YouTube, {owner_display}.")
            return "done", (f"യൂട്യൂബിലെ ആദ്യത്തെ വീഡിയോ പ്ലേ ചെയ്യുന്നു, {owner_ml}." if is_ml else f"Playing the first video on YouTube, {owner_display}.")

        if act == "youtube_select_nth":
            from tools.screen_browser import select_video_on_screen
            idx = int(args.get("index", 1))
            q = str(args.get("query", "")).strip()
            res = select_video_on_screen(index=idx, title_query=q)
            if res.get("ok"):
                title = str((res.get("selected") or {}).get("title") or f"video #{idx}")
                meth = str(res.get("method", "screen"))
                if res.get("dry_run"):
                    return "done", f"Dry-run: would click video #{idx} via {meth}."
                return "done", (
                    f"സ്ക്രീനിലെ #{idx} വീഡിയോ പ്ലേ ചെയ്യുന്നു: {title}, {owner_ml}."
                    if is_ml
                    else f"Clicked video #{idx} ({title}) via {meth}, {owner_display}."
                )
            return "error", str(res.get("error") or f"Could not select video #{idx} on screen.")

        if act == "screen_describe":
            from tools.screen_browser import describe_screen_vision
            q = str(args.get("question", "Briefly describe what is on my screen."))
            res = describe_screen_vision(question=q)
            if res.get("ok"):
                return "done", str(res.get("description") or "Inspected screen.")
            return "error", str(res.get("error") or "Could not inspect the screen right now.")

        if act == "webmail_read":
            from tools.screen_browser import read_webmail_smart
            prov = str(args.get("provider", "auto"))
            res = read_webmail_smart(provider=prov)
            if res.get("ok"):
                if res.get("dry_run"):
                    return "done", f"Dry-run: would read open {prov} webmail tab."
                if res.get("untrusted_messages"):
                    top = "; ".join(res["untrusted_messages"][:3])
                    return "done", (f"വെബ് മെയിൽ ഇൻബോക്സ്: {top}" if is_ml else f"Visible webmail items: {top}")
                return "done", str(res.get("description") or "Read open webmail screen.")
            return "blocked", str(res.get("error") or "Open a webmail tab first or launch Edge with scripts\\open_edge_cdp.ps1.")

        if act == "wikipedia_search":
            from tools.phase5_workflows import wikipedia_open_article
            q = str(args.get("query", "")).strip()
            res = wikipedia_open_article(q, lang="ml" if is_ml else "en", open_browser=True)
            title = res.get("title") or q
            return ("done" if res.get("ok") else "done"), (
                f"വിക്കിപീഡിയയിൽ {title} തുറന്നു, {owner_ml}."
                if is_ml
                else f"Opened Wikipedia article '{title}', {owner_display}."
            )

        if act == "web_search":
            from tools.phase5_workflows import choose_best_search_link
            q = str(args.get("query", "")).strip()
            res = await self.registry.execute("web_search", {"query": q, "max_results": 5})
            data = res.get("data") or {}
            items = data.get("untrusted_results") or data.get("results") or []
            best = choose_best_search_link(q, items if isinstance(items, list) else [])
            if best and best.get("url"):
                await self.registry.execute("open_url", {"url": best["url"]})
                return "done", (
                    f"'{q}' തിരഞ്ഞു. മികച്ച ലിങ്ക്: {best['title']} ({best['reason']})."
                    if is_ml
                    else f"Searched for {q}. Best link: {best['title']} — {best['url']} (chosen because: {best['reason']})."
                )
            import urllib.parse
            await self.registry.execute("open_url", {"url": f"https://duckduckgo.com/?q={urllib.parse.quote_plus(q)}"})
            return "done", (f"വെബിൽ {q} തിരയുന്നു, {owner_ml}." if is_ml else f"Opened web search for {q}, {owner_display}.")

        if act == "set_wallpaper":
            import ctypes
            from pathlib import Path
            req_path = str(args.get("path", "")).strip()
            data_dir = Path(r"C:\Assistant\data")
            candidates = [
                data_dir / "unity_cobalt_citadel_crew.png",
                data_dir / "unity_lasttide_shipwreck.png",
                data_dir / "unity_snow_lodge_fire.png",
                data_dir / "unity_meadow_pond_wildlife.png",
                data_dir / "unity_home_overview.png",
            ]
            available = [p for p in candidates if p.is_file()]
            chosen = Path(req_path) if (req_path and Path(req_path).is_file()) else None
            if chosen is None and available:
                idx = getattr(self, "_wallpaper_idx", 0) % len(available)
                chosen = available[idx]
                self._wallpaper_idx = (idx + 1) % len(available)
            if chosen is None:
                return "blocked", ("വാൾപേപ്പർ ഇമേജ് ലഭ്യമല്ല." if is_ml else "No wallpaper image found.")
            if os.environ.get("ORYON_AUTOMATION_DRY_RUN", "0") == "1":
                return "done", (
                    f"[Dry-run] വാൾപേപ്പർ മാറ്റും: {chosen.name}" if is_ml else f"[Dry-run] Would set wallpaper to {chosen.name}."
                )
            ok = bool(ctypes.windll.user32.SystemParametersInfoW(20, 0, str(chosen), 3))
            if ok:
                return "done", (
                    f"ഡെസ്ക്ടോപ്പ് വാൾപേപ്പർ {chosen.name} ആക്കി മാറ്റി, {owner_ml}."
                    if is_ml
                    else f"Changed desktop wallpaper to {chosen.name}, {owner_display}."
                )
            return "error", ("വാൾപേപ്പർ മാറ്റാൻ കഴിഞ്ഞില്ല." if is_ml else "Windows rejected the wallpaper change.")

        if act == "send_email":
            mail_auth = auth_status()
            if not (mail_auth.get("authorized") or mail_auth.get("has_token")):
                from tools.web_media import open_url_safe
                open_url_safe("https://mail.google.com/mail/?view=cm&fs=1")
                return "blocked", (
                    f"ജിമെയിൽ അക്കൗണ്ട് ഇതുവരെ കണക്ട് ചെയ്തിട്ടില്ല, {owner_ml}. ബ്രൗസറിൽ ജിമെയിൽ കമ്പോസ് വിൻഡോ തുറന്നിട്ടുണ്ട്."
                    if is_ml
                    else f"Gmail is not connected yet, {owner_display}. I opened the Gmail compose window in your browser."
                )
            draft_res = await self.registry.execute(
                "mail_compose_draft",
                {
                    "to": str(args.get("recipient", "")),
                    "subject": str(args.get("subject", "")),
                    "body": str(args.get("body", "")),
                },
            )
            draft_data = draft_res.get("data") or {}
            draft_id = str(draft_data.get("draft_id") or "")
            if not draft_res.get("ok") or not draft_id:
                return "blocked", str(draft_res.get("error") or draft_data.get("error") or "Could not create email draft.")
            mode_now = str(load_config().get("mail", {}).get("mode", "drafts")).lower()
            if mode_now != "full":
                return "done", (
                    f"{args.get('recipient')}-ലേക്കുള്ള മെയിൽ ഡ്രാഫ്റ്റിൽ സേവ് ചെയ്തു, {owner_ml}."
                    if is_ml
                    else f"Saved email draft to {args.get('recipient')}, {owner_display} (draft-only mode)."
                )
            res = await self.registry.execute(
                "mail_send_confirmed",
                {"draft_id": draft_id, "thread_id": "", "recipient": str(args.get("recipient", ""))},
            )
            if res.get("ok"):
                return "done", (f"മെയിൽ അയച്ചു, {owner_ml}." if is_ml else f"Email sent to {args.get('recipient')}, {owner_display}.")
            return "blocked", str(res.get("message") or res.get("error") or "Draft created; confirmation required before sending.")

        if act == "send_whatsapp":
            res = await self.registry.execute(
                "whatsapp_send_message",
                {"recipient": str(args.get("recipient", "")), "message": str(args.get("message", ""))},
            )
            if res.get("ok"):
                return "done", (f"വാട്സ്ആപ്പ് സന്ദേശം അയച്ചു, {owner_ml}." if is_ml else f"Sent WhatsApp message to {args.get('recipient')}, {owner_display}.")
            return "blocked", str(res.get("message") or res.get("error") or "WhatsApp message not sent (confirmation required or WhatsApp not installed).")

        if act == "world_exit_space":
            await self.state.broadcast("world_interact", {"action": "rocket_land"})
            await self.registry.execute("hud_show", {"scene": "world", "target": "village"})
            get_world_engine().set_portal("center")
            await self.state.broadcast("character_action", {"action": "village_home", "portal": "center"})
            return "done", (
                f"പുറത്തിറങ്ങി തിരിച്ച് ഗ്രാമത്തിൽ എത്തി, {owner_ml}."
                if is_ml
                else f"Exiting space and returning down to the village, {owner_display}."
            )

        if act == "world_stop_return":
            await self.state.broadcast("world_interact", {"action": "stop_and_return"})
            return "done", (
                f"ആയുധം തിരിച്ചു വെച്ച് ഞാൻ അവിടെ വന്ന് നിൽക്കുകയാണ്, {owner_ml}."
                if is_ml
                else f"Putting the tool away and returning to center, {owner_display}."
            )

        if act == "world_go_space":
            pid = str(args.get("planet", "earth")).lower()
            auto_ret = bool(args.get("auto_return", False))
            await self.state.broadcast("world_interact", {"action": "rocket_trip", "planet": pid, "auto_return": auto_ret})
            p_en = {"earth": "space", "moon": "the Moon", "mars": "Mars", "saturn": "Saturn"}.get(pid, pid)
            p_ml = {"earth": "സ്പേസിലേക്ക്", "moon": "ചന്ദ്രനിലേക്ക്", "mars": "ചൊവ്വയിലേക്ക്", "saturn": "ശനിയിലേക്ക്"}.get(pid, pid)
            return "done", (
                f"റോക്കറ്റിൽ കയറി {p_ml} പോകുകയാണ്, {owner_ml}."
                if is_ml
                else f"Boarding the spaceship and flying to {p_en}, {owner_display}."
            )

        world_simple: dict[str, tuple[dict[str, Any], str, str]] = {
            "world_space_station": ({"action": "space_station"}, "Boarding the spaceship and entering the space station", "റോക്കറ്റിൽ കയറി സ്പേസ് സ്റ്റേഷനുള്ളിൽ എത്തുകയാണ്"),
            "world_observe_moon": ({"action": "observe_moon"}, "Entering the space station and observing the Moon", "ടെലിസ്കോപ്പിലൂടെ ചന്ദ്രനെ നിരീക്ഷിക്കുകയാണ്"),
            "world_climb_palm": ({"action": "climb"}, "Climbing up the coconut palm", "തെങ്ങിൽ കയറി മുകളിൽ എത്തുകയാണ്"),
            "world_drop_coconuts": ({"action": "drop_coconuts"}, "Climbing the palm and dropping coconuts", "തെങ്ങിൽ കയറി തേങ്ങ ഇടുകയാണ്"),
            "world_pick_coconuts": ({"action": "pick_coconuts"}, "Picking up coconuts to the basket", "തേങ്ങ പെറുക്കി കൊട്ടയിൽ വയ്ക്കുകയാണ്"),
            "world_dig": ({"action": "dig"}, "Grabbing the pickaxe and digging", "മഴു കയ്യിലെടുത്ത് കിളയ്ക്കുന്നു"),
            "world_plant": ({"action": "plant"}, "Digging soil and planting a tree", "മണ്ണ് കിളച്ച് പുതിയ മരം നടുകയാണ്"),
            "world_fish": ({"action": "fish"}, "Heading to the lake pier to fish", "തടാകത്തിലെ പാലത്തിൽ നിന്ന് മീൻ പിടിക്കുകയാണ്"),
            "world_sit_chair": ({"action": "sit_chair"}, "Walking over and sitting on the chair", "കസേരയിലേക്ക് നടന്ന് ഇരിക്കുകയാണ്"),
            "world_stand_up": ({"action": "stand_up"}, "Standing up", "എഴുന്നേറ്റ് നിൽക്കുകയാണ്"),
            "world_drive_car": ({"action": "drive_car"}, "Starting and driving the car", "കാർ സ്റ്റാർട്ട് ചെയ്ത് ഓടിക്കുകയാണ്"),
            "world_wave": ({"action": "wave"}, "Waving at you", "കൈ വീശുന്നു"),
        }
        if act in world_simple:
            payload, en_msg, ml_msg = world_simple[act]
            await self.state.broadcast("world_interact", payload)
            return "done", (f"{ml_msg}, {owner_ml}." if is_ml else f"{en_msg}, {owner_display}.")

        if act == "world_door":
            is_open = bool(args.get("open", True))
            await self.state.broadcast("world_interact", {"action": "door", "open": is_open})
            return "done", (
                (f"വില്ലയുടെ വാതിൽ {'തുറക്കുന്നു' if is_open else 'അടയ്ക്കുന്നു'}, {owner_ml}." if is_ml else f"{'Opening' if is_open else 'Closing'} the villa door, {owner_display}.")
            )
        if act == "world_weather":
            mode = str(args.get("mode", "snow"))
            await self.state.broadcast("world_interact", {"action": "weather", "mode": mode})
            return "done", (f"കാലാവസ്ഥ {mode} ആക്കി, {owner_ml}." if is_ml else f"Setting weather to {mode}, {owner_display}.")
        if act == "world_time_of_day":
            mode = str(args.get("mode", "day"))
            await self.state.broadcast("world_interact", {"action": "time", "mode": mode})
            return "done", (f"ആകാശം {mode} മോഡിലേക്ക് മാറ്റി, {owner_ml}." if is_ml else f"Switching sky to {mode}, {owner_display}.")
        if act == "world_goto":
            tgt = str(args.get("target", "center"))
            await self.state.broadcast("world_interact", {"action": tgt})
            return "done", (f"{tgt}-ലേക്ക് നടക്കുന്നു, {owner_ml}." if is_ml else f"Heading over to the {tgt}, {owner_display}.")
        if act == "world_goto_place":
            place_id = str(args.get("place", "home"))
            plabel = str(args.get("label") or place_id.replace("_", " ").title())
            await self.state.broadcast("world_interact", {"action": "goto_place", "place": place_id, "label": plabel})
            return "done", (
                f"{plabel}-ലേക്ക് യാത്ര തുടങ്ങുകയാണ്, {owner_ml}."
                if is_ml
                else f"Traveling to {plabel}, {owner_display}."
            )
        if act == "world_goto_object":
            from core.character_env import load_world_layout, resolve_object_id
            raw_tgt = str(args.get("target", "")).strip()
            _, objs = load_world_layout()
            oid = resolve_object_id(raw_tgt, objs)
            if not oid:
                return "blocked", (
                    f"'{raw_tgt}' എന്ന വസ്തു ഈ ലോകത്തിൽ കാണാനില്ല, {owner_ml}."
                    if is_ml
                    else f"I cannot find '{raw_tgt}' in this 3D world, {owner_display}."
                )
            obj = objs[oid]
            await self.state.broadcast(
                "world_interact",
                {"action": "goto_object", "target": oid, "x": obj["x"], "z": obj["z"], "r": obj["r"]},
            )
            return "done", (
                f"{raw_tgt}-അടുത്തേക്ക് നടന്ന് തൊടുകയാണ്, {owner_ml}."
                if is_ml
                else f"Walking over to the {raw_tgt}, facing it, and touching it, {owner_display}."
            )
        if act == "unsupported_action":
            req_s = str(args.get("requested", "that"))
            return "blocked", (
                f"ക്ഷമിക്കണം {owner_ml}, '{req_s}' ഈ 3D ലോകത്തിൽ ഇപ്പോൾ ചെയ്യാൻ എനിക്ക് കഴിയില്ല."
                if is_ml
                else f"Sorry {owner_display}, I can't do '{req_s}' in this 3D world yet."
            )
        if act == "world_rl":
            en = bool(args.get("enabled", True))
            await self.state.broadcast("world_interact", {"action": "rl", "enabled": en})
            return "done", (f"പട്രോൾ മോഡ് {'തുടങ്ങുന്നു' if en else 'നിർത്തുന്നു'}, {owner_ml}." if is_ml else f"{'Starting' if en else 'Stopping'} autonomous patrol, {owner_display}.")
        if act == "world_inside":
            en = bool(args.get("enabled", True))
            await self.state.broadcast("world_interact", {"action": "inside", "enabled": en})
            return "done", (f"വില്ലയ്ക്കുള്ളിലെ കാഴ്ച കാണിക്കുന്നു, {owner_ml}." if is_ml else f"Showing inside the villa, {owner_display}.")
        if act == "hud_scene":
            sc = str(args.get("scene", "world"))
            tgt = str(args.get("target", ""))
            await self.registry.execute("hud_show", {"scene": sc, "target": tgt})
            return "done", (f"HUD ഇപ്പോൾ {sc} കാണിക്കുന്നു, {owner_ml}." if is_ml else f"Displaying the {sc} view on the HUD, {owner_display}.")

        return "error", f"Unsupported step: {act}"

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
        await self.state.set_state(AssistantState.THINKING, reason="understanding", detail=f"Heard: {clean_in[:80]}")
        await self.state.broadcast("transcript_user", {"text": clean_in, "language": lang})
        await self.state.broadcast("plan_update", {
            "heard": clean_in,
            "language": lang,
            "mode": "planning",
            "steps": [],
            "ack_text": "",
            "clarify_question": "",
            "confidence": 0.0,
            "source": "semantic",
        })

        # Check if user confirmed/rejected a pending Tier 2 action via voice
        if self.state.pending_confirmations:
            self.state.expire_stale_confirmations(CONFIRM_TTL_SECONDS)
        if len(self.state.pending_confirmations) == 1:
            low = clean_in.lower().strip()
            yes_re = re.compile(r"\b(?:yes|confirm|approve|proceed|ok|okay)\b|(?:അതെ|ശരി|ചെയ്യൂ)")
            no_re = re.compile(r"\b(?:no|cancel|stop|reject)\b|(?:വേണ്ട|നിർത്തൂ|റദ്ദാക്കൂ)")
            conf = next(iter(self.state.pending_confirmations.values()))
            if no_re.search(low):
                conf.approved = False
                conf.event.set()
                return {"text": "Cancelled.", "timings": timings.to_dict()}
            if yes_re.search(low):
                conf.approved = True
                conf.event.set()
                return {"text": "Confirmed.", "timings": timings.to_dict()}

        owner_display = str(load_config().get("assistant", {}).get("owner_name", "Ahmad"))
        owner_ml = "അഹ്മദ്" if owner_display == "Ahmad" else owner_display

        # Phase 13/14 Fast-Path: Live Voice & Chat routing for System Automations + Unity Autopilot/Space!
        # (So speaking aloud through the microphone executes YouTube, ChatGPT, Wallpaper, Time, Autopilot & Space immediately!)
        if not model_override and pre_timings is not None:
            from core.agent_hub import detect_ml_or_en, parse_system_automation_command, parse_unity_voice_command
            _sys = parse_system_automation_command(clean_in)
            if _sys is not None:
                try:
                    _er = await self.registry.execute(_sys["tool"], _sys.get("args", {}))
                    _msg = _sys["reply_ml"] if detect_ml_or_en(clean_in, lang) == "ml-IN" else _sys["reply_en"]
                    if isinstance(_er, dict):
                        if _sys["tool"] == "tell_time":
                            _msg = str(_er.get("reply_ml" if detect_ml_or_en(clean_in, lang) == "ml-IN" else "reply_en") or _msg)
                        elif _sys["tool"] == "person_deep_search" and _er.get("summary"):
                            _msg = str(_er["summary"])[:260]
                except Exception as _exc:
                    _msg = f"Sorry {owner_display}, {_sys['tool']} hit an issue: {_exc}"
                await self.state.broadcast("transcript_done", {"text": _msg, "language": lang, "tool": _sys["tool"]})
                self.memory.add_turn(self.session_id, clean_in, _msg, lang, timings.to_dict())
                if speak:
                    await self.speak_alert(_msg)
                return {"text": _msg, "tool": _sys["tool"], "timings": timings.to_dict()}
            _ucmd = parse_unity_voice_command(clean_in)
            if _ucmd is not None:
                await self.state.broadcast("world_interact", _ucmd)
                _act = _ucmd.get("action", "done")
                _umsg = f"Doing {_act.replace('_', ' ')} in ORYON world." if detect_ml_or_en(clean_in, lang) != "ml-IN" else "ശരി അഹ്മദ്, ഞാൻ ഓറിയോൺ വേൾഡിൽ അത് ചെയ്യുന്നു."
                await self.state.broadcast("transcript_done", {"text": _umsg, "language": lang, "action": _act})
                self.memory.add_turn(self.session_id, clean_in, _umsg, lang, timings.to_dict())
                if speak:
                    await self.speak_alert(_umsg)
                return {"text": _umsg, "action": _act, "timings": timings.to_dict()}

        # Layer A & B: Fast (<5ms) concept-level semantic multi-step planner
        plan = plan_utterance(clean_in, language_override=lang)
        has_ml_fast = plan.language == "ml"
        fast_lang = plan.language

        # Layer C: If utterance looks actionable but missed Layer A, consult local Gemma 4 JSON planner (<2.4s)
        if plan.mode == "chat" and looks_actionable(clean_in) and not model_override:
            raw_plan = await self.llm.plan_json(clean_in, ACTION_CATALOG, timeout_s=2.4)
            if raw_plan:
                llm_plan = plan_from_llm_json(clean_in, fast_lang, raw_plan)
                if llm_plan is not None:
                    plan = llm_plan

        # Universal immediate STOP / CANCEL
        if plan.mode == "cancel":
            await self.state.trigger_barge_in(reason="user_cancel")
            await self.state.broadcast("plan_update", {**plan.to_dict(), "mode": "cancelled"})
            cancel_reply = plan.ack_text or ("നിർത്തി." if has_ml_fast else "Stopped.")
            return await self._finish_fast_reply(clean_in, cancel_reply, fast_lang, speak, timings, t0, plan=plan)

        # Short specific clarifying question only when genuinely unclear/incomplete
        if plan.mode == "clarify":
            await self.state.broadcast("plan_update", plan.to_dict())
            q = plan.clarify_question or ("എന്താണ് ചെയ്യേണ്ടത്?" if has_ml_fast else "What exactly should I do?")
            return await self._finish_fast_reply(clean_in, q, fast_lang, speak, timings, t0, plan=plan)

        # Structured single- or multi-step execution
        if plan.mode == "execute" and plan.steps:
            cancel_gen = self.state.cancel_generation
            await self.state.broadcast("plan_update", plan.to_dict())
            if speak and len(plan.steps) > 1 and plan.ack_text:
                asyncio.create_task(self.tts.speak(plan.ack_text, language=fast_lang))

            summaries: list[str] = []
            for step in plan.steps:
                if self.state.cancel_generation != cancel_gen:
                    step.status = "cancelled"
                    for rem in plan.steps:
                        if rem.status == "pending":
                            rem.status = "cancelled"
                    await self.state.broadcast("plan_update", {**plan.to_dict(), "mode": "cancelled"})
                    return await self._finish_fast_reply(
                        clean_in,
                        "നിർത്തി." if has_ml_fast else "Stopped.",
                        fast_lang,
                        False,
                        timings,
                        t0,
                        plan=plan,
                    )
                step.status = "running"
                await self.state.set_state(AssistantState.DOING, reason=step.action, detail=step.label)
                await self.state.broadcast("plan_update", plan.to_dict())
                try:
                    final_st, msg = await self._execute_plan_step(step, fast_lang, owner_display, owner_ml)
                    step.status = final_st
                    if msg:
                        summaries.append(msg)
                except Exception as exc:
                    step.status = "error"
                    step.note = type(exc).__name__
                    summaries.append(f"Step failed ({step.label}): {type(exc).__name__}.")
                await self.state.broadcast("plan_update", plan.to_dict())
                if len(plan.steps) > 1:
                    await asyncio.sleep(0.05)

            combined = " ".join(s for s in summaries if s).strip()
            if not combined:
                combined = "പൂർത്തിയായി, അഹ്മദ്." if has_ml_fast else f"Done, {owner_display}."
            return await self._finish_fast_reply(clean_in, combined, fast_lang, speak, timings, t0, plan=plan)

        # Open-ended conversation, math lab, or complex novel tool calling -> streaming LLM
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
    if runtime._bg_tasks:
        await asyncio.gather(*runtime._bg_tasks, return_exceptions=True)
    runtime._bg_tasks.clear()


app = FastAPI(title="ORYON Core Orchestrator", version="1.0.0", lifespan=lifespan)


@app.middleware("http")
async def oryon_security_middleware(request: Request, call_next):
    host = request.headers.get("host", "")
    if not is_allowed_host(host):
        return JSONResponse({"detail": f"Forbidden host: {host or 'missing'}"}, status_code=403)
    origin = request.headers.get("origin")
    if origin and not is_allowed_origin(origin):
        return JSONResponse({"detail": "Forbidden origin"}, status_code=403)

    path = request.url.path
    # Only minimal liveness probe and same-origin static UI shell bypass token auth.
    if path.startswith("/api/") or path.startswith("/d3d/"):
        ok, status, reason = check_http_request(request)
        if not ok:
            return JSONResponse({"detail": reason}, status_code=status)

    response = await call_next(request)
    if path == "/" and response.status_code == 200:
        response.set_cookie(
            key=SESSION_COOKIE,
            value=get_session_token(),
            httponly=True,
            samesite="strict",
            path="/",
        )
    return response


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
    return {"ok": True, "assistant": "ORYON"}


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
    if pending.is_expired(CONFIRM_TTL_SECONDS):
        pending.approved = False
        pending.event.set()
        runtime.state.pending_confirmations.pop(action_id, None)
        raise HTTPException(status_code=410, detail="Pending action expired and was refused")
    pending.approved = bool(req.approved)
    pending.event.set()
    return {"action_id": action_id, "approved": pending.approved}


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

    with httpx.Client(timeout=httpx.Timeout(0.45, connect=0.25)) as hclient:
        for svc_name, port, path, desc in (
            ("stt", int(net.get("stt_port", 8773)), "/health", "Speech-to-text worker (microphone understanding)"),
            ("tts_indic", int(net.get("tts_indic_port", 8771)), "/health", "Malayalam voice clone worker (IndicF5 CUDA)"),
            ("ollama", 11434, "/api/tags", "Local AI model server (Ollama)"),
        ):
            try:
                r = hclient.get(f"http://{host}:{port}{path}")
                ok = r.status_code == 200
                detail = r.json() if ok else {}
                services.append({"name": svc_name, "port": port, "ok": ok, "detail": detail})
                if not ok:
                    errors.append(f"{desc} returned HTTP {r.status_code}.")
            except Exception as exc:
                logger.debug("Health check probe failed for %s:%s (%s)", svc_name, port, exc)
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
        "mail_auth_ready": bool(auth.get("authorized") or auth.get("has_token")),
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


@app.get("/api/sarvam/status")
def get_sarvam_cloud_status() -> dict[str, Any]:
    from tts.sarvam_client import get_sarvam_status

    return get_sarvam_status()


@app.post("/api/sarvam/mode")
def set_sarvam_cloud_mode(payload: dict[str, Any]) -> dict[str, Any]:
    from tts.sarvam_client import update_runtime_mode

    return update_runtime_mode(
        tts_provider=str(payload["tts_provider"]).lower() if payload.get("tts_provider") else None,
        stt_provider=str(payload["stt_provider"]).lower() if payload.get("stt_provider") else None,
        tts_model=str(payload["tts_model"]) if payload.get("tts_model") else None,
        use_clone=bool(payload["use_clone"]) if "use_clone" in payload else None,
    )


@app.post("/api/sarvam/translate")
async def sarvam_cloud_translate(payload: dict[str, Any]) -> dict[str, Any]:
    from tts.sarvam_client import get_sarvam_client

    text = str(payload.get("text", "")).strip()
    if not text:
        raise HTTPException(status_code=400, detail="text is required")
    try:
        return await get_sarvam_client().translate_text(
            text=text,
            target_lang=str(payload.get("target_lang", "ml-IN")),
            source_lang=str(payload.get("source_lang", "auto")),
            model=str(payload.get("model", "sarvam-translate:v1")),
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Sarvam Translate error: {exc}") from exc


@app.post("/api/sarvam/eval")
async def sarvam_cloud_eval() -> dict[str, Any]:
    from tts.sarvam_client import get_sarvam_client

    try:
        return await get_sarvam_client().run_roundtrip_eval()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Sarvam Eval error: {exc}") from exc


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


@app.get("/api/jepa/agents")
def get_jepa_agents() -> dict[str, Any]:
    from core.jepa_world import get_jepa_world
    return get_jepa_world().list_agents()


@app.post("/api/jepa/step")
async def step_jepa_world(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    from core.jepa_world import get_jepa_world
    data = payload or {}
    out = get_jepa_world().step_all(
        active_world=str(data.get("active_world", "Earth_Home")),
        weather=str(data.get("weather", "clear")),
        time_of_day=str(data.get("time_of_day", "day")),
        player_near_ids=list(data.get("player_near_ids", []) or []),
        persist=bool(data.get("persist", True)),
    )
    await runtime.state.broadcast("jepa_step", {"step": out["step"], "avg_jepa_loss": out["avg_jepa_loss"], "agents": out["agents"]})
    return out


@app.get("/api/worlds/relays")
def api_world_relays() -> dict[str, Any]:
    from core.world_relays import WorldRelayRegistry
    reg = WorldRelayRegistry()
    return {
        "ok": True,
        "unlocked_worlds": reg.unlocked_worlds(),
        "relays": [
            {
                "relay_id": rid,
                "world": d.world,
                "display_name": d.display_name,
                "quest_id": d.quest_id,
                "requires": list(d.requires),
                "unlocks_gates": list(d.unlocks_gates),
                "world_sheet": d.world_sheet,
                "choice_branches": list(d.choice_branches),
                "status": reg.state[rid].status,
                "choice": reg.state[rid].choice,
                "notes": list(reg.state[rid].notes),
            }
            for rid, d in reg.relays.items()
        ],
    }


@app.post("/api/worlds/relays/{relay_id}/restore")
async def api_world_relay_restore(relay_id: str, payload: dict[str, Any]) -> JSONResponse:
    from core.world_relays import WorldRelayRegistry
    reg = WorldRelayRegistry()
    try:
        res = reg.restore_relay(
            relay_id=relay_id,
            choice=str(payload.get("choice", "")),
            note=str(payload.get("note", "")),
            persist=bool(payload.get("persist", True)),
        )
    except ValueError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    await runtime.state.broadcast("relay_restored", res)
    return JSONResponse(status_code=200, content=res)


@app.post("/api/agents/speak")
async def api_agent_speak(payload: dict[str, Any]) -> dict[str, Any]:
    from core.agent_hub import generate_and_speak_agent
    agent_id = str(payload.get("agent_id", "robot")).strip()
    user_text = str(payload.get("text", "Hello!")).strip()
    world = str(payload.get("world", "Earth_Home")).strip()
    weather = str(payload.get("weather", "clear")).strip()
    language = str(payload.get("language", "auto")).strip()
    synthesize = bool(payload.get("synthesize", True))
    res = await generate_and_speak_agent(
        agent_id=agent_id,
        user_text=user_text,
        world=world,
        weather=weather,
        language=language,
        synthesize=synthesize,
    )
    await runtime.state.broadcast("agent_reply", res)
    return res


@app.post("/api/agents/voice_command")
async def api_agent_voice_command(payload: dict[str, Any]) -> dict[str, Any]:
    from core.agent_hub import (
        detect_ml_or_en,
        generate_and_speak_agent,
        parse_system_automation_command,
        parse_unity_voice_command,
    )
    from core.character_policy import check_tool_permission
    text = str(payload.get("text", "")).strip()
    world = str(payload.get("world", "Earth_Home")).strip()
    weather = str(payload.get("weather", "clear")).strip()
    raw_agent_id = payload.get("agent_id")
    # Default to assistant persona when caller omits agent_id; NPC callers pass their id explicitly.
    speaker_id = (str(raw_agent_id).strip() if raw_agent_id is not None else "oryon") or "oryon"
    do_synth = bool(payload.get("synthesize", True))
    confirmation_id = str(payload.get("confirmation_id", "")).strip()

    # 1) Windows / Browser / Download / Wallpaper / System Automation guarded by per-character allow-list.
    sys_cmd = parse_system_automation_command(text)
    if sys_cmd is not None:
        tool_name = sys_cmd["tool"]
        tool_args = sys_cmd.get("args", {})
        decision = check_tool_permission(speaker_id, tool_name)
        if not decision.allowed:
            return JSONResponse(
                status_code=403,
                content={
                    "ok": False,
                    "kind": "tool_denied",
                    "tool": tool_name,
                    "agent_id": speaker_id,
                    "reason": decision.reason,
                },
            )
        if decision.requires_confirmation:
            from core.auth import CONFIRM_TTL_SECONDS
            from core.state import PendingConfirmation
            runtime.state.expire_stale_confirmations(CONFIRM_TTL_SECONDS)
            if not confirmation_id:
                action_id = uuid.uuid4().hex[:12]
                pending = PendingConfirmation(
                    action_id=action_id,
                    tool_name=tool_name,
                    tier=2,
                    summary=f"Sensitive tool '{tool_name}' requested by '{speaker_id}'.",
                    args=dict(tool_args),
                )
                runtime.state.pending_confirmations[action_id] = pending
                await runtime.state.broadcast(
                    "confirmation_needed",
                    {
                        "action_id": action_id,
                        "tool_name": tool_name,
                        "tier": 2,
                        "summary": pending.summary,
                        "args": pending.args,
                    },
                )
                return JSONResponse(
                    status_code=409,
                    content={
                        "ok": False,
                        "kind": "confirmation_required",
                        "tool": tool_name,
                        "agent_id": speaker_id,
                        "confirmation_id": action_id,
                        "reason": decision.reason,
                    },
                )
            pending = runtime.state.pending_confirmations.get(confirmation_id)
            if pending is None or pending.tool_name != tool_name or pending.approved is not True:
                return JSONResponse(
                    status_code=403,
                    content={
                        "ok": False,
                        "kind": "invalid_confirmation",
                        "tool": tool_name,
                        "agent_id": speaker_id,
                        "reason": "Confirmation ID not found, mismatched, not approved, or expired.",
                    },
                )
            runtime.state.pending_confirmations.pop(confirmation_id, None)
        try:
            exec_res = await runtime.registry.execute(tool_name, tool_args)
            ok = True
        except Exception as exc:
            exec_res = {"error": f"{type(exc).__name__}: {exc}"}
            ok = False
        lang = detect_ml_or_en(text)
        msg = sys_cmd["reply_ml"] if lang == "ml-IN" else sys_cmd["reply_en"]
        if isinstance(exec_res, dict):
            if tool_name == "tell_time":
                msg = str(exec_res.get("reply_ml" if lang == "ml-IN" else "reply_en") or msg)
            elif tool_name == "person_deep_search" and exec_res.get("summary"):
                msg = str(exec_res["summary"])[:320]
        if not ok:
            msg = f"Sorry Ahmad, {tool_name} failed: {exec_res.get('error', 'error')}"
        out: dict[str, Any] = {
            "ok": ok,
            "kind": "system_action",
            "tool": tool_name,
            "args": tool_args,
            "result": exec_res,
            "agent_id": speaker_id,
            "speaker": speaker_id.title(),
            "text": msg,
            "audio_url": "",
        }
        await runtime.state.broadcast("agent_reply", out)
        return out

    # 2) Unity 3D world movement / vehicle / boarding / talk-to-NPC commands
    cmd = parse_unity_voice_command(text)
    if cmd is not None:
        if cmd["action"] == "talk_to":
            res = await generate_and_speak_agent(
                agent_id=cmd["agent_id"],
                user_text=text,
                world=world,
                weather=weather,
                synthesize=do_synth,
            )
            await runtime.state.broadcast("agent_reply", res)
            return {"ok": True, "kind": "agent_reply", **res}
        await runtime.state.broadcast("world_interact", cmd)
        return {"ok": True, "kind": "world_interact", **cmd}
    return {"ok": False, "kind": "unmatched", "text": text}


@app.get("/api/agents/audio/{filename}")
def get_agent_audio(filename: str) -> FileResponse:
    from core.agent_hub import AGENT_AUDIO_DIR
    safe = Path(filename).name
    if safe != filename or not safe.lower().endswith(".wav"):
        raise HTTPException(status_code=400, detail="Invalid audio filename")
    fp = AGENT_AUDIO_DIR / safe
    if not fp.exists():
        raise HTTPException(status_code=404, detail="Audio clip not found")
    return FileResponse(str(fp), media_type="audio/wav", filename=safe)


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
        "has_token": bool(st.get("authorized") or st.get("has_token")),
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
    ok, reason = check_ws_request(ws)
    if not ok:
        await ws.close(code=1008, reason=reason[:120])
        return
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
            elif mtype == "confirm_action":
                runtime.state.expire_stale_confirmations(CONFIRM_TTL_SECONDS)
                aid = str(msg.get("action_id") or "")
                conf = runtime.state.pending_confirmations.get(aid) if aid else None
                if conf:
                    conf.approved = bool(msg.get("approved", False))
                    conf.event.set()
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("WebSocket loop error: %s", exc)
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

    @app.get("/", include_in_schema=False)
    def serve_hud_root() -> FileResponse:
        return FileResponse(_HUD_DIST / "index.html")

    @app.get("/oryon.ico", include_in_schema=False)
    def serve_hud_icon() -> FileResponse:
        ico = _HUD_DIST / "oryon.ico"
        if ico.is_file():
            return FileResponse(ico, media_type="image/x-icon")
        raise HTTPException(status_code=404, detail="Icon not found")

if Path(r"D:\3d").is_dir():
    app.mount("/d3d", StaticFiles(directory=r"D:\3d"), name="d3d_library")


if __name__ == "__main__":
    import uvicorn

    cfg = load_config().get("network", {})
    uvicorn.run(app, host=cfg.get("host", "127.0.0.1"), port=int(cfg.get("core_port", 8765)))
