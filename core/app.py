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

_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from audio.capture import AudioPipeline
from core.alerts import ProactiveAlertEngine
from core.config import ROOT_DIR, load_config
from core.harness import OryonHarness
from core.memory import OryonMemory, nfc
from core.state import AssistantState, OryonStateMachine, TurnTimings
from llm.client import OryonLLMClient
from tools.builtin_tools import register_all_tools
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
    models: list[str] = ["gemma4:e4b", "gemma4:e2b"]


class OryonRuntime:
    def __init__(self) -> None:
        self.memory = OryonMemory()
        self.state = OryonStateMachine()
        self.harness = OryonHarness(self.memory)
        self.registry = ToolRegistry(self.memory, self.state)
        self.tts = TTSRouter(self.state)
        register_all_tools(self.registry, self.memory, self.state, speak_callback=self.speak_alert)
        self.llm = OryonLLMClient(self.memory, self.state, self.registry)
        self.alerts = ProactiveAlertEngine(self.memory, self.state, speak_fn=self.speak_alert)
        self.audio = AudioPipeline(self.state, on_utterance=self._on_voice_utterance)
        self.session_id = uuid.uuid4().hex[:10]
        self._ws_clients: set[WebSocket] = set()
        self._bg_tasks: list[asyncio.Task[Any]] = []

        self.state.active_theme = str(self.memory.get_pref("theme", load_config().get("hud", {}).get("default_theme", "FORGE")))
        self.state.subscribe(self._on_event)

    async def _on_event(self, event: dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        payload = json.dumps(event, ensure_ascii=False)
        for ws in list(self._ws_clients):
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._ws_clients.discard(ws)

    async def speak_alert(self, message: str) -> None:
        await self.tts.speak(message, language="auto")

    async def _on_voice_utterance(self, text: str, lang: str, pre_timings: dict[str, float]) -> None:
        await self.handle_user_turn(text, language=lang, speak=True, pre_timings=pre_timings)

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

        cancel_gen = self.state.cancel_generation
        full_reply = ""
        pending_buf = ""
        tts_tasks: list[asyncio.Task[Any]] = []
        tts_t0: float | None = None
        first_tts_ms = 0.0
        called_tools: set[str] = set()

        async def _speak_sentence(sent: str) -> None:
            nonlocal first_tts_ms
            if self.state.cancel_generation != cancel_gen:
                return
            t_seg = time.perf_counter()
            ms = await self.tts.speak(sent, language=lang if lang in ("ml", "en") else "auto")
            if first_tts_ms == 0.0:
                first_tts_ms = ms or ((time.perf_counter() - t_seg) * 1000.0)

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
                                if tts_t0 is None:
                                    tts_t0 = time.perf_counter()
                                tts_tasks.append(asyncio.create_task(_speak_sentence(s_clean)))
                        pending_buf = parts[-1]
            elif kind == "tool_call":
                called_tools.add(ev["name"])
                await self.state.broadcast("tool_call", {"name": ev["name"], "args": ev["args"]})
            elif kind == "tool_result":
                await self.state.broadcast("tool_result", {"name": ev["name"], "result": ev["result"]})
            elif kind == "done":
                full_reply = ev["text"]

        if speak and pending_buf.strip() and self.state.cancel_generation == cancel_gen:
            tts_tasks.append(asyncio.create_task(_speak_sentence(pending_buf.strip())))

        for task in tts_tasks:
            await task

        timings.tts_first_chunk_ms = first_tts_ms
        timings.total_ms = (time.perf_counter() - t0) * 1000.0
        self.state.last_timings = timings

        # Deterministic HUD scene fallback if Malayalam/English view command skipped hud_show
        if self.state.cancel_generation == cancel_gen and "hud_show" not in called_tools:
            low_in = clean_in.lower()
            if any(k in low_in for k in ("ഭൂമി", "earth")):
                await self.registry.execute("hud_show", {"scene": "earth", "target": "Earth"})
                called_tools.add("hud_show")
            elif any(k in low_in for k in ("saturn", "ശനി", "solar system", "സൗരയൂഥം", "mars", "jupiter")):
                tgt = "Saturn" if ("saturn" in low_in or "ശനി" in low_in) else ""
                await self.registry.execute("hud_show", {"scene": "solar", "target": tgt})
                called_tools.add("hud_show")

        if not full_reply.strip() and self.state.cancel_generation == cancel_gen and called_tools:
            if "hud_show" in called_tools:
                ml_scene = {
                    "earth": "ഭൂമി",
                    "solar": "സൗരയൂഥം",
                    "core": "കോർ",
                    "math": "ഗണിത ലാബ്",
                    "telemetry": "ടെലിമെട്രി",
                    "harness": "ഹാർനസ്",
                }.get(self.state.active_scene, self.state.active_scene)
                full_reply = (
                    f"HUD ഇപ്പോൾ {ml_scene} കാണിക്കുന്നു."
                    if lang == "ml"
                    else f"Displaying the {self.state.active_scene} view on the HUD."
                )
            else:
                full_reply = "പൂർത്തിയായി." if lang == "ml" else "Done."
            if speak:
                await _speak_sentence(full_reply)

        if full_reply:
            self.memory.add_turn(
                session_id=self.session_id,
                user_text=clean_in,
                assistant_text=full_reply,
                language=lang,
                timings=timings.to_dict(),
            )
        await self.state.broadcast("transcript_done", {"text": full_reply, "timings": timings.to_dict()})

        if not speak and self.state.cancel_generation == cancel_gen:
            await self.state.set_state(AssistantState.FOLLOW_UP, reason="reply_done")

        return {"text": full_reply, "timings": timings.to_dict()}


runtime = OryonRuntime()


@asynccontextmanager
async def lifespan(_: FastAPI):
    runtime._bg_tasks.append(asyncio.create_task(runtime.alerts.start()))
    if os.environ.get("ORYON_ENABLE_MIC", "0") == "1":
        runtime._bg_tasks.append(asyncio.create_task(runtime.audio.start()))
    yield
    runtime.alerts.stop()
    runtime.audio.stop()
    for t in runtime._bg_tasks:
        t.cancel()


app = FastAPI(title="ORYON Core Orchestrator", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "assistant": "ORYON", "state": runtime.state.state.value}


@app.get("/api/state")
def get_state() -> dict[str, Any]:
    return {
        "assistant": "ORYON",
        "state": runtime.state.state.value,
        "scene": runtime.state.active_scene,
        "theme": runtime.state.active_theme,
        "language": runtime.state.language_override,
        "timings": runtime.state.last_timings.to_dict(),
        "telemetry": get_system_telemetry(),
        "reminders": runtime.memory.list_reminders("pending"),
        "turns": runtime.memory.recent_turns(12),
    }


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
    return {
        "harness_memory": runtime.memory.get_harness_memory(),
        "draft_memory": runtime.memory.list_drafts(limit=30),
        "audit_log": runtime.memory.list_audit(limit=30),
    }


@app.post("/api/harness/memory")
def add_harness_memory(req: HarnessNoteRequest) -> dict[str, Any]:
    runtime.memory.put_harness_memory(req.namespace, req.mem_key, req.content)
    return {"ok": True}


@app.post("/api/harness/compare")
async def compare_models(req: CompareRequest) -> dict[str, Any]:
    candidates = [
        (m, (lambda mdl=m: runtime.llm.complete_once(req.prompt, model_override=mdl)))
        for m in req.models
    ]
    res = await runtime.harness.compare_candidates(req.prompt, candidates)
    await runtime.state.broadcast("harness_compare", res)
    return res


@app.get("/api/memory/export")
def export_memory() -> dict[str, Any]:
    return runtime.memory.export_all()


@app.delete("/api/memory")
def delete_memory() -> dict[str, Any]:
    runtime.memory.delete_all()
    return {"ok": True}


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
                asyncio.create_task(
                    runtime.handle_user_turn(
                        msg.get("text", ""),
                        language=msg.get("language", "auto"),
                        speak=bool(msg.get("speak", True)),
                    )
                )
            elif mtype == "set_theme":
                th = str(msg.get("theme", "FORGE")).upper()
                if th in ("FORGE", "VIRIDIAN", "CRIMSON"):
                    runtime.state.active_theme = th
                    runtime.memory.set_pref("theme", th)
                    await runtime.state.broadcast("hud_theme", {"theme": th})
            elif mtype == "set_scene":
                sc = str(msg.get("scene", "core")).lower()
                runtime.state.active_scene = sc
                await runtime.state.broadcast("hud_scene", {"scene": sc})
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
    except WebSocketDisconnect:
        runtime._ws_clients.discard(ws)


if __name__ == "__main__":
    import uvicorn

    cfg = load_config().get("network", {})
    uvicorn.run(app, host=cfg.get("host", "127.0.0.1"), port=int(cfg.get("core_port", 8765)))
