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
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from audio.capture import AudioPipeline
from core.alerts import ProactiveAlertEngine
from core.config import ROOT_DIR, load_config
from core.harness import OryonHarness
from core.memory import OryonMemory, nfc
from core.privacy import sanitize_ui_payload, sanitize_ui_text
from core.state import AssistantState, OryonStateMachine, TurnTimings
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
        self.audio = AudioPipeline(self.state, on_utterance=self._on_voice_utterance)
        self.session_id = uuid.uuid4().hex[:10]
        self._ws_clients: set[WebSocket] = set()
        self._bg_tasks: list[asyncio.Task[Any]] = []

        self.state.active_theme = str(self.memory.get_pref("theme", load_config().get("hud", {}).get("default_theme", "FORGE")))
        self.state.subscribe(self._on_event)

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
        if any(trig in low_creator for trig in creator_triggers):
            creator_name = str(load_config().get("assistant", {}).get("creator_name", "Ahmad"))
            has_ml = lang == "ml" or any(0x0D00 <= ord(ch) <= 0x0D7F for ch in clean_in)
            creator_reply = (
                f"{creator_name} ആണ് എന്നെ ഉണ്ടാക്കിയത്."
                if creator_name != "Ahmad"
                else (
                    "അഹ്മദ് ആണ് എന്നെ ഉണ്ടാക്കിയത്."
                    if has_ml
                    else "Ahmad created me."
                )
            )
            if speak:
                await self.tts.speak(creator_reply, language="ml" if has_ml else "en")
            timings.total_ms = (time.perf_counter() - t0) * 1000.0
            await self.state.broadcast("transcript_done", {"text": creator_reply, "timings": timings.to_dict()})
            self.memory.add_turn(self.session_id, clean_in, creator_reply, "ml" if has_ml else "en", timings.to_dict())
            return {"text": creator_reply, "timings": timings.to_dict()}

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

        if re.match(r"^\s*[a-z][a-z0-9_]*\(.*\)\s*$", full_reply.strip(), re.DOTALL):
            full_reply = ""
            pending_buf = ""

        if speak and pending_buf.strip() and self.state.cancel_generation == cancel_gen:
            tts_tasks.append(asyncio.create_task(_speak_sentence(pending_buf.strip())))

        for task in tts_tasks:
            await task

        timings.tts_first_chunk_ms = first_tts_ms
        timings.total_ms = (time.perf_counter() - t0) * 1000.0
        self.state.last_timings = timings

        # Deterministic HUD scene / privacy fallback if view command skipped tool call
        if self.state.cancel_generation == cancel_gen and "hud_show" not in called_tools:
            low_in = clean_in.lower()
            if any(k in low_in for k in ("ഭൂമി", "earth")):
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
            if "hud_show" in called_tools:
                ml_scene = {
                    "earth": "ഭൂമി",
                    "solar": "സൗരയൂഥം",
                    "core": "കോർ",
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
    runtime._bg_tasks.append(asyncio.create_task(runtime.mail_watcher.start()))
    if os.environ.get("ORYON_ENABLE_MIC", "0") == "1":
        runtime._bg_tasks.append(asyncio.create_task(runtime.audio.start()))
    yield
    runtime.alerts.stop()
    runtime.mail_watcher.stop()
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
    cfg = load_config()
    dev_mode = bool(cfg.get("assistant", {}).get("dev_mode", False))
    hud_cfg = cfg.get("hud", {})
    raw = {
        "assistant": "ORYON",
        "state": runtime.state.state.value,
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
    """Quick non-blocking health snapshot for HUD Health Check panel."""
    tel = get_system_telemetry()
    auth = auth_status()
    raw = {
        "ok": True,
        "scene": runtime.state.active_scene,
        "mail_auth_ready": bool(auth.get("has_token")),
        "mail_mode": load_config().get("mail", {}).get("mode", "drafts"),
        "mail_paused": runtime.mail_pipeline.paused,
        "cpu_percent": tel.get("cpu_percent"),
        "ram_percent": tel.get("ram_percent"),
        "gpu_available": bool((tel.get("gpu") or {}).get("available")),
        "battery_percent": (tel.get("battery") or {}).get("percent"),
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
                if th in ("FORGE", "VIRIDIAN", "CRIMSON", "CONTRAST"):
                    runtime.state.active_theme = th
                    runtime.memory.set_pref("theme", th)
                    await runtime.state.broadcast("hud_theme", {"theme": th})
            elif mtype == "set_privacy":
                enabled = bool(msg.get("enabled", True))
                runtime.state.privacy_screen = enabled
                await runtime.state.broadcast("privacy_screen", {"enabled": enabled})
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
