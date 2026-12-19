"""ORYON Bilingual TTS Router, Streaming Sentence Pipeline, and Audio Player."""

from __future__ import annotations

import asyncio
import io
import re
import time
from typing import Any

import httpx
import numpy as np
import sounddevice as sd
import soundfile as sf

from core.config import load_config
from core.state import AssistantState, OryonStateMachine
from tts.normalizer import normalize_for_tts, split_script_segments


SENTENCE_BOUNDARY_RE = re.compile(r"(?<=[.!?।|\n])\s+")


class TTSRouter:
    """Routes Malayalam segments to IndicF5 and English segments to Qwen3-TTS (or Kokoro/SAPI fallback)."""

    def __init__(self, state: OryonStateMachine) -> None:
        self.state = state
        self._play_lock = asyncio.Lock()

    async def synthesize_segment(self, text: str, lang: str = "auto") -> tuple[bytes, dict[str, str]]:
        norm_text, resolved = normalize_for_tts(text, lang=lang)
        if not norm_text:
            return b"", {}
        cfg = load_config()
        net = cfg.get("network", {})
        host = net.get("host", "127.0.0.1")

        if resolved == "ml":
            url = f"http://{host}:{int(net.get('tts_indic_port', 8771))}/tts"
            payload = {"text": norm_text}
        else:
            eng = cfg.get("tts", {}).get("english_engine", "qwen3-tts")
            if eng == "indicf5":
                url = f"http://{host}:{int(net.get('tts_indic_port', 8771))}/tts"
                payload = {"text": norm_text}
            else:
                url = f"http://{host}:{int(net.get('tts_qwen_port', 8772))}/tts"
                payload = {"text": norm_text, "engine": "kokoro" if eng == "kokoro" else "qwen3", "language": "English"}

        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            return resp.content, dict(resp.headers)

    async def play_wav_bytes(self, wav_bytes: bytes, cancel_gen: int) -> None:
        if not wav_bytes or self.state.cancel_generation != cancel_gen:
            return
        data, sr = sf.read(io.BytesIO(wav_bytes), dtype="float32")
        if data.ndim > 1:
            data = data.mean(axis=1)

        block_size = max(1, int(sr * 0.05))
        idx = 0

        def _play_sync() -> None:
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
                    await self.state.broadcast("audio_level", {"level": 0.0})
                    return
                chunk = data[idx : idx + block_size]
                rms = float(np.sqrt(np.mean(chunk**2))) if len(chunk) else 0.0
                level = min(1.0, rms * 5.0)
                self.state.audio_level = level
                await self.state.broadcast("audio_level", {"level": level})
                idx += block_size
                await asyncio.sleep(0.05)
            sd.wait()
            self.state.audio_level = 0.0
            await self.state.broadcast("audio_level", {"level": 0.0})

    async def speak(self, text: str, language: str = "auto") -> float:
        """Speak complete or mixed-script text; returns first-chunk synthesis latency in ms."""
        cancel_gen = self.state.cancel_generation
        await self.state.set_state(AssistantState.SPEAKING, reason="tts_speak")
        segments = split_script_segments(text) if language == "auto" else [(text, language)]
        first_chunk_ms = 0.0
        t0 = time.perf_counter()

        for seg_text, seg_lang in segments:
            if self.state.cancel_generation != cancel_gen:
                break
            try:
                wav_bytes, _ = await self.synthesize_segment(seg_text, lang=seg_lang)
                if first_chunk_ms == 0.0:
                    first_chunk_ms = (time.perf_counter() - t0) * 1000.0
                await self.play_wav_bytes(wav_bytes, cancel_gen)
            except Exception as exc:
                # Non-blocking fallback if voice workers aren't booted yet
                await self._offline_tts_fallback(seg_text)
                if first_chunk_ms == 0.0:
                    first_chunk_ms = (time.perf_counter() - t0) * 1000.0
                await self.state.broadcast("tts_fallback", {"error": str(exc)})

        if self.state.cancel_generation == cancel_gen:
            await self.state.set_state(AssistantState.FOLLOW_UP, reason="tts_done")
        return first_chunk_ms

    @staticmethod
    async def _offline_tts_fallback(text: str) -> None:
        import shutil
        import sys

        safe = text.replace('"', " ").replace("'", " ")
        if sys.platform == "win32":
            cmd = f'Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak("{safe}")'
            proc = await asyncio.create_subprocess_exec(
                "powershell", "-NoProfile", "-Command", cmd,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await proc.wait()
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
