"""16 kHz microphone capture, Silero VAD end-of-speech, openWakeWord, and push-to-talk."""

from __future__ import annotations

import asyncio
import io
import time
from pathlib import Path
from typing import Any, Awaitable, Callable

import httpx
import numpy as np
import sounddevice as sd
import soundfile as sf

from core.config import ROOT_DIR, load_config
from core.state import AssistantState, OryonStateMachine


class AudioPipeline:
    """Handles continuous mic stream, wake-word trigger, VAD endpointing, and STT dispatch."""

    def __init__(
        self,
        state: OryonStateMachine,
        on_utterance: Callable[[str, str, dict[str, float]], Awaitable[None]],
    ) -> None:
        self.state = state
        self.on_utterance = on_utterance
        self._running = False
        self._ptt_event = asyncio.Event()
        self._vad_model: Any = None
        self._oww_model: Any = None

    def trigger_push_to_talk(self) -> None:
        """Triggered by Ctrl+Space hotkey or HUD microphone button."""
        self._ptt_event.set()

    def _load_vad(self) -> Any:
        if self._vad_model is not None:
            return self._vad_model
        try:
            from silero_vad import load_silero_vad

            self._vad_model = load_silero_vad()
        except Exception:
            self._vad_model = None
        return self._vad_model

    def _load_wakeword(self) -> Any:
        if self._oww_model is not None:
            return self._oww_model
        custom_model = ROOT_DIR / "models" / "wakeword" / "oryon.onnx"
        try:
            from openwakeword.model import Model

            if custom_model.exists():
                self._oww_model = Model(wakeword_models=[str(custom_model)], inference_framework="onnx")
            else:
                self._oww_model = None
        except Exception:
            self._oww_model = None
        return self._oww_model

    async def start(self) -> None:
        self._running = True
        cfg = load_config()
        aud = cfg.get("audio", {})
        sr = int(aud.get("sample_rate", 16000))
        chunk_samples = 512  # 32ms frame for Silero VAD @ 16kHz
        vad_silence_ms = int(aud.get("vad_silence_ms", 700))
        vad_threshold = float(aud.get("vad_threshold", 0.5))
        half_duplex = bool(aud.get("half_duplex", True))

        vad = await asyncio.to_thread(self._load_vad)
        oww = await asyncio.to_thread(self._load_wakeword)

        loop = asyncio.get_running_loop()
        q: asyncio.Queue[np.ndarray] = asyncio.Queue(maxsize=128)

        def _callback(indata: np.ndarray, frames: int, time_info: Any, status: Any) -> None:
            mono = indata[:, 0].copy()
            try:
                loop.call_soon_threadsafe(q.put_nowait, mono)
            except asyncio.QueueFull:
                pass

        try:
            stream = sd.InputStream(samplerate=sr, channels=1, dtype="float32", blocksize=chunk_samples, callback=_callback)
            stream.start()
        except Exception as exc:
            await self.state.broadcast("alert", {"level": "warn", "title": "Microphone", "message": f"Audio input unavailable: {exc}"})
            return

        recording_chunks: list[np.ndarray] = []
        speech_started = False
        silence_ms = 0.0
        wake_ts = 0.0

        try:
            while self._running:
                if self._ptt_event.is_set():
                    self._ptt_event.clear()
                    wake_ts = time.perf_counter()
                    if self.state.state == AssistantState.SPEAKING:
                        await self.state.trigger_barge_in(reason="ptt_barge_in")
                    else:
                        await self.state.set_state(AssistantState.LISTENING, reason="push_to_talk")
                    recording_chunks.clear()
                    speech_started = False
                    silence_ms = 0.0

                try:
                    chunk = await asyncio.wait_for(q.get(), timeout=0.1)
                except asyncio.TimeoutError:
                    continue

                if half_duplex and self.state.state == AssistantState.SPEAKING:
                    # Still evaluate wakeword for barge-in if trained model exists
                    if oww is not None:
                        pcm16 = (chunk * 32767.0).astype(np.int16)
                        preds = oww.predict(pcm16)
                        if any(v > 0.55 for v in preds.values()):
                            wake_ts = time.perf_counter()
                            await self.state.trigger_barge_in(reason="wakeword_barge_in")
                            recording_chunks.clear()
                            speech_started = False
                            silence_ms = 0.0
                    continue

                if self.state.state == AssistantState.SLEEP:
                    if oww is not None:
                        pcm16 = (chunk * 32767.0).astype(np.int16)
                        preds = oww.predict(pcm16)
                        if any(v > 0.55 for v in preds.values()):
                            wake_ts = time.perf_counter()
                            await self.state.set_state(AssistantState.LISTENING, reason="wakeword")
                            recording_chunks.clear()
                            speech_started = False
                            silence_ms = 0.0
                    continue

                if self.state.state in (AssistantState.LISTENING, AssistantState.FOLLOW_UP):
                    rms = float(np.sqrt(np.mean(chunk**2)))
                    self.state.audio_level = min(1.0, rms * 8.0)

                    is_speech = rms > 0.015
                    if vad is not None:
                        try:
                            import torch

                            prob = float(vad(torch.from_numpy(chunk), sr).item())
                            is_speech = prob >= vad_threshold
                        except Exception:
                            pass

                    if is_speech:
                        if not speech_started:
                            if self.state.state == AssistantState.FOLLOW_UP:
                                await self.state.set_state(AssistantState.LISTENING, reason="followup_speech")
                            speech_started = True
                        recording_chunks.append(chunk)
                        silence_ms = 0.0
                    elif speech_started:
                        recording_chunks.append(chunk)
                        silence_ms += (chunk_samples / sr) * 1000.0
                        if silence_ms >= vad_silence_ms:
                            audio_arr = np.concatenate(recording_chunks)
                            recording_chunks.clear()
                            speech_started = False
                            silence_ms = 0.0
                            vad_ms = silence_ms
                            wake_ms = (time.perf_counter() - wake_ts) * 1000.0 if wake_ts else 0.0
                            await self._dispatch_stt(audio_arr, sr, wake_ms=wake_ms, vad_ms=float(vad_silence_ms))
        finally:
            stream.stop()
            stream.close()

    def stop(self) -> None:
        self._running = False

    async def _dispatch_stt(self, audio_arr: np.ndarray, sr: int, wake_ms: float, vad_ms: float) -> None:
        from audio.speaker_verify import verify_owner_voice

        buf = io.BytesIO()
        sf.write(buf, audio_arr, samplerate=sr, format="WAV")
        wav_bytes = buf.getvalue()

        verify = await verify_owner_voice(wav_bytes, audio_arr, sr=sr)
        if not verify["allowed"]:
            await self.state.broadcast(
                "alert",
                {
                    "level": "warn",
                    "title": "OWNER VOICE LOCK",
                    "message": f"Ignored non-owner speaker (similarity={verify['score']:.2f} < {verify['threshold']:.2f}). Only {verify['owner']} is authorized.",
                },
            )
            await self.state.broadcast("owner_voice_rejected", verify)
            await self.state.set_state(AssistantState.SLEEP, reason="owner_voice_rejected")
            return

        cfg = load_config().get("network", {})
        stt_url = f"http://{cfg.get('host', '127.0.0.1')}:{int(cfg.get('stt_port', 8773))}/transcribe"
        await self.state.set_state(AssistantState.THINKING, reason="stt_transcribe")

        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    stt_url,
                    files={"audio": ("utterance.wav", wav_bytes, "audio/wav")},
                    data={"language": self.state.language_override},
                )
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:
            await self.state.broadcast("alert", {"level": "warn", "title": "STT Error", "message": str(exc)})
            await self.state.set_state(AssistantState.SLEEP, reason="stt_error")
            return

        stt_ms = float(data.get("latency_ms", (time.perf_counter() - t0) * 1000.0))
        text = (data.get("text") or "").strip()
        lang = data.get("language", "en")
        if not text:
            await self.state.set_state(AssistantState.FOLLOW_UP, reason="empty_transcript")
            return
        await self.on_utterance(text, lang, {"wake_ms": wake_ms, "vad_ms": vad_ms, "stt_ms": stt_ms})
