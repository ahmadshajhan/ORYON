"""ORYON Bilingual TTS Router, Streaming Sentence Pipeline, and Audio Player."""

from __future__ import annotations

import asyncio
import io
import logging
import re
import time
from typing import Any

logger = logging.getLogger(__name__)

import httpx
import numpy as np
import soundfile as sf

try:
    import sounddevice as sd
except Exception as _sd_exc:
    logger.debug("sounddevice unavailable (headless audio): %s", _sd_exc)
    sd = None  # type: ignore[assignment]

from core.config import ROOT_DIR, load_config
from core.state import AssistantState, OryonStateMachine
from tts.normalizer import normalize_for_tts, split_script_segments
from tts.sarvam_client import get_sarvam_client, get_sarvam_tts_provider


SENTENCE_BOUNDARY_RE = re.compile(r"(?<=[.!?।|\n])\s+")


def _split_for_smooth_tts(text: str) -> list[str]:
    """Split replies into short sentence/clause chunks so GPU synth finishes ahead of playback (zero stutter)."""
    raw_sents = [s.strip() for s in SENTENCE_BOUNDARY_RE.split(text) if s.strip()] or [text]
    chunks: list[str] = []
    for sent in raw_sents:
        words = sent.split()
        if len(words) > 12 and "," in sent:
            buf = ""
            for part in sent.split(","):
                p = part.strip()
                if not p:
                    continue
                cand = f"{buf}, {p}" if buf else p
                if len(cand.split()) > 10 and buf:
                    chunks.append(buf)
                    buf = p
                else:
                    buf = cand
            if buf:
                chunks.append(buf)
        else:
            chunks.append(sent)
    return chunks


class TTSRouter:
    """Routes Malayalam sentences to IndicF5 and English sentences to Qwen3-TTS with zero overlap/conflict."""

    def __init__(self, state: OryonStateMachine) -> None:
        self.state = state
        self._play_lock = asyncio.Lock()
        self._speak_lock = asyncio.Lock()
        self._http: httpx.AsyncClient | None = None

    def _get_http(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(
                timeout=45.0,
                limits=httpx.Limits(max_connections=8, max_keepalive_connections=4),
            )
        return self._http

    async def synthesize_segment(self, text: str, lang: str = "auto") -> tuple[bytes, dict[str, str]]:
        norm_text, resolved = normalize_for_tts(text, lang=lang)
        if not norm_text:
            return b"", {}
        cfg = load_config()
        net = cfg.get("network", {})
        host = net.get("host", "127.0.0.1")

        # Cloud route: Sarvam AI (Ahmad's cloned voice first -> Bulbul v3/v4-flash fallback).
        # Keeps local IndicF5 / Kokoro / SAPI 100% untouched whenever ORYON_TTS_PROVIDER=local or cloud fails.
        if get_sarvam_tts_provider() == "sarvam":
            try:
                sr_res = await get_sarvam_client().synthesize_preferred(norm_text, lang=resolved)
                return sr_res.wav_bytes, sr_res.headers
            except Exception as exc:
                print(f"[TTS] Sarvam Cloud failed ({resolved}), falling back to local: {type(exc).__name__}: {exc}", flush=True)

        if resolved == "ml":
            url = f"http://{host}:{int(net.get('tts_indic_port', 8771))}/tts"
            payload = {"text": norm_text}
        else:
            eng = str(cfg.get("tts", {}).get("english_engine", "sapi")).lower()
            if eng == "sapi":
                # Zero-RAM instant (<50ms) clear English voice on Windows without competing with IndicF5/Ollama VRAM
                return b"", {"x-engine": "sapi-direct"}
            if eng == "indicf5":
                print("[TTS] WARN: english_engine=indicf5 is Indic-script only and produces garbled Latin English.", flush=True)
                url = f"http://{host}:{int(net.get('tts_indic_port', 8771))}/tts"
                tts_cfg = cfg.get("tts", {})
                # Route English through fast CUDA BF16 IndicF5 using Ahmad's English reference clip when available
                ref_en = ROOT_DIR / str(tts_cfg.get("ref_audio_en", "data/voices/user_en.wav"))
                ref_en_txt_p = ROOT_DIR / str(tts_cfg.get("ref_text_en_file", "data/voices/user_en.txt"))
                payload = {"text": norm_text}
                if ref_en.exists() and ref_en_txt_p.exists():
                    ref_txt_val = ref_en_txt_p.read_text(encoding="utf-8").strip()
                    if ref_txt_val:
                        payload["ref_audio_path"] = str(ref_en)
                        payload["ref_text"] = ref_txt_val
            else:
                url = f"http://{host}:{int(net.get('tts_qwen_port', 8772))}/tts"
                payload = {"text": norm_text, "engine": "kokoro" if eng == "kokoro" else "qwen3", "language": "English"}

        req_timeout = 30.0 if (resolved != "ml" and "8772" in url) else (45.0 if resolved != "ml" else 35.0)
        client = self._get_http()
        resp = await client.post(url, json=payload, timeout=req_timeout)
        resp.raise_for_status()
        return resp.content, dict(resp.headers)

    async def play_wav_bytes(self, wav_bytes: bytes, cancel_gen: int) -> None:
        if not wav_bytes or self.state.cancel_generation != cancel_gen:
            return
        if sd is None:
            logger.debug("Skipping audio playback: sounddevice unavailable")
            return
        data, sr = sf.read(io.BytesIO(wav_bytes), dtype="float32")
        if data.ndim > 1:
            data = data.mean(axis=1)

        block_size = max(1, int(sr * 0.032))
        idx = 0

        def _play_sync() -> None:
            sd.stop()
            sd.play(data, samplerate=sr, blocking=False)

        async with self._play_lock:
            if self.state.cancel_generation != cancel_gen:
                return
            await asyncio.to_thread(_play_sync)
            total = len(data)
            while idx < total:
                if self.state.cancel_generation != cancel_gen:
                    sd.stop()
                    self.state.audio_level = 0.0
                    await self.state.broadcast("audio_level", {"level": 0.0, "source": "idle"})
                    return
                chunk = data[idx : idx + block_size]
                rms = float(np.sqrt(np.mean(chunk**2))) if len(chunk) else 0.0
                level = min(1.0, rms * 5.8)
                self.state.audio_level = level
                await self.state.broadcast("audio_level", {"level": round(level, 3), "source": "assistant"})
                idx += block_size
                await asyncio.sleep(0.032)
            await asyncio.to_thread(sd.wait)
            self.state.audio_level = 0.0
            await self.state.broadcast("audio_level", {"level": 0.0, "source": "idle"})

    async def speak(self, text: str, language: str = "auto") -> float:
        """Speak text strictly serialized in ONE consistent cloned voice per sentence (no overlapping SAPI)."""
        clean_in = (text or "").strip()
        if not clean_in:
            return 0.0
        cancel_gen = self.state.cancel_generation
        first_chunk_ms = 0.0
        t0 = time.perf_counter()

        async with self._speak_lock:
            if self.state.cancel_generation != cancel_gen:
                return 0.0
            always_listen = bool(load_config().get("audio", {}).get("always_listen_owner", True))
            done_state = AssistantState.LISTENING if always_listen else AssistantState.FOLLOW_UP
            # Stay THINKING during GPU synthesis so ORYON never goes deaf in SPEAKING while waiting on TTS workers
            await self.state.set_state(AssistantState.THINKING, reason="tts_synth")
            sentences = _split_for_smooth_tts(clean_in)
            synth_q: asyncio.Queue[tuple[str, str, bytes | None, str | None] | None] = asyncio.Queue(maxsize=3)

            async def _producer() -> None:
                for sent in sentences:
                    if self.state.cancel_generation != cancel_gen:
                        break
                    _, resolved = normalize_for_tts(sent, lang=language)
                    try:
                        t_s = time.perf_counter()
                        use_sarvam_cloud = get_sarvam_tts_provider() == "sarvam"
                        if not use_sarvam_cloud and resolved != "ml" and str(load_config().get("tts", {}).get("english_engine", "sapi")).lower() == "sapi":
                            await synth_q.put((sent, resolved, b"", None))
                            continue
                        wav_bytes, hdrs = await self.synthesize_segment(sent, lang=resolved)
                        print(
                            f"[TTS] {resolved} ok (engine={hdrs.get('x-engine','local')}, {len(wav_bytes)}B, cache={hdrs.get('x-cache','?')}, {(time.perf_counter()-t_s)*1000:.0f}ms): {ascii(sent[:40])}",
                            flush=True,
                        )
                        await synth_q.put((sent, resolved, wav_bytes, None))
                    except Exception as exc:
                        print(f"[TTS] ERROR ({resolved}): {type(exc).__name__}: {ascii(str(exc))}", flush=True)
                        await synth_q.put((sent, resolved, None, f"{type(exc).__name__}: {exc}"))
                await synth_q.put(None)

            prod_task = asyncio.create_task(_producer())
            try:
                while True:
                    item = await synth_q.get()
                    if item is None:
                        break
                    if self.state.cancel_generation != cancel_gen:
                        break
                    sent, resolved, wav_bytes, err_msg = item
                    if first_chunk_ms == 0.0:
                        first_chunk_ms = (time.perf_counter() - t0) * 1000.0
                    if wav_bytes == b"" and resolved != "ml" and str(load_config().get("tts", {}).get("english_engine", "sapi")).lower() == "sapi":
                        await self.state.set_state(AssistantState.SPEAKING, reason="tts_sapi_play")
                        async with self._play_lock:
                            if self.state.cancel_generation == cancel_gen:
                                await self._offline_tts_fallback(sent)
                        print(f"[TTS] en ok (sapi-direct, {(time.perf_counter()-t0)*1000:.0f}ms): {ascii(sent[:40])}", flush=True)
                    elif wav_bytes:
                        await self.state.set_state(AssistantState.SPEAKING, reason="tts_play")
                        await self.play_wav_bytes(wav_bytes, cancel_gen)
                    elif resolved == "ml":
                        # NEVER let English Windows SAPI speak Malayalam text or collide over cloned voice
                        await self.state.broadcast(
                            "tts_fallback",
                            {"error": f"Malayalam voice worker busy/offline: {err_msg}", "skipped_sapi": True},
                        )
                    else:
                        allow_sapi = bool(load_config().get("tts", {}).get("allow_sapi_fallback", False))
                        if allow_sapi:
                            await self.state.set_state(AssistantState.SPEAKING, reason="tts_fallback_play")
                            async with self._play_lock:
                                if self.state.cancel_generation == cancel_gen:
                                    await self._offline_tts_fallback(sent)
                            await self.state.broadcast("tts_fallback", {"error": err_msg or "tts_error"})
                        else:
                            # Never silently substitute Windows SAPI robot voice for owner's cloned voice
                            await self.state.broadcast(
                                "tts_fallback",
                                {"error": f"English voice clone worker busy/offline: {err_msg}", "skipped_sapi": True},
                            )
                            await self.state.broadcast(
                                "alert",
                                {
                                    "level": "warn",
                                    "title": "VOICE CLONE BUSY",
                                    "message": "Your cloned voice engine is still warming up or busy (skipped default system voice).",
                                },
                            )
            finally:
                if not prod_task.done():
                    prod_task.cancel()
                    try:
                        await prod_task
                    except (asyncio.CancelledError, Exception) as exc:
                        logger.debug("TTS producer task cancelled/stopped: %s", exc)
                if self.state.cancel_generation == cancel_gen:
                    await self.state.set_state(done_state, reason="tts_done")
        return first_chunk_ms

    @staticmethod
    async def _offline_tts_fallback(text: str) -> None:
        import shutil
        import sys

        safe = text.replace('"', " ").replace("'", " ").replace("`", " ").replace("$", " ")
        if sys.platform == "win32":
            cmd = (
                "Add-Type -AssemblyName System.Speech; "
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                "$s.Rate = 1; "
                f'$s.Speak("{safe}")'
            )
            proc = await asyncio.create_subprocess_exec(
                "powershell", "-NoProfile", "-Command", cmd,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            try:
                await proc.wait()
            except asyncio.CancelledError:
                proc.kill()
                raise
            return
        for tool in ("spd-say", "espeak-ng", "espeak"):
            exe = shutil.which(tool)
            if exe:
                args = [exe, safe] if tool != "spd-say" else [exe, "--wait", safe]
                proc = await asyncio.create_subprocess_exec(
                    *args,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                await proc.wait()
                return
