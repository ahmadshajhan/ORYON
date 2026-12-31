"""16 kHz microphone capture, Silero VAD end-of-speech, openWakeWord, and push-to-talk."""

from __future__ import annotations

import asyncio
import io
import logging
import time
from pathlib import Path
from typing import Any, Awaitable, Callable

import httpx
import numpy as np
import soundfile as sf

logger = logging.getLogger(__name__)
try:
    import sounddevice as sd
except Exception as _sd_exc:
    logger.debug("sounddevice unavailable (headless audio): %s", _sd_exc)
    sd = None  # type: ignore[assignment]

from core.config import ROOT_DIR, load_config
from core.state import AssistantState, OryonStateMachine


class AudioPipeline:
    """Handles continuous mic stream, wake-word trigger, VAD endpointing, and STT dispatch."""

    def __init__(
        self,
        state: OryonStateMachine,
        on_utterance: Callable[[str, str, dict[str, float]], Awaitable[None]],
        is_hud_connected: Callable[[], bool] | None = None,
    ) -> None:
        self.state = state
        self.on_utterance = on_utterance
        self._is_hud_connected = is_hud_connected
        self._running = False
        self._ptt_event = asyncio.Event()
        self._vad_model: Any = None
        self._oww_model: Any = None
        self._stt_client: httpx.AsyncClient | None = None
        self._last_sent_nonzero_lvl: bool = False

    def trigger_push_to_talk(self) -> None:
        """Triggered by Ctrl+Space hotkey or HUD microphone button."""
        self._ptt_event.set()

    def _load_vad(self) -> Any:
        if self._vad_model is not None:
            return self._vad_model
        # Skip heavy torch import unless explicitly enabled — adaptive NumPy VAD starts in <1ms with zero GIL freeze
        if not bool(load_config().get("audio", {}).get("use_silero_vad", False)):
            self._torch = None
            self._vad_model = None
            return None
        try:
            import torch  # pre-import in worker thread so event loop never stalls on first mic chunk
            from silero_vad import load_silero_vad

            self._torch = torch
            try:
                self._vad_model = load_silero_vad(onnx=True)
            except Exception:
                self._vad_model = load_silero_vad()
        except Exception:
            self._torch = None
            self._vad_model = None
        return self._vad_model

    def _load_wakeword(self) -> Any:
        if self._oww_model is not None:
            return self._oww_model
        custom_model = ROOT_DIR / "models" / "wakeword" / "oryon.onnx"
        if not custom_model.exists():
            self._oww_model = None
            return None
        try:
            from openwakeword.model import Model

            self._oww_model = Model(wakeword_models=[str(custom_model)], inference_framework="onnx")
        except Exception:
            self._oww_model = None
        return self._oww_model

    async def start(self) -> None:
        self._running = True
        cfg = load_config()
        aud = cfg.get("audio", {})
        sr = int(aud.get("sample_rate", 16000))
        chunk_samples = 512  # 32ms frame for Silero VAD @ 16kHz
        vad_silence_ms = int(aud.get("vad_silence_ms", 520))
        vad_threshold = float(aud.get("vad_threshold", 0.55))
        max_utterance_samples = int(sr * float(aud.get("max_utterance_sec", 7.5)))
        half_duplex = bool(aud.get("half_duplex", True))

        vad = await asyncio.to_thread(self._load_vad)
        oww = await asyncio.to_thread(self._load_wakeword)

        loop = asyncio.get_running_loop()
        q: asyncio.Queue[np.ndarray] = asyncio.Queue(maxsize=128)

        def _safe_enqueue(data: np.ndarray) -> None:
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                q.put_nowait(data)
            except asyncio.QueueFull:
                pass

        def _callback(indata: np.ndarray, frames: int, time_info: Any, status: Any) -> None:
            mono = indata[:, 0].copy()
            try:
                loop.call_soon_threadsafe(_safe_enqueue, mono)
            except RuntimeError:
                pass

        if sd is None:
            await self.state.broadcast("alert", {"level": "warn", "title": "Microphone", "message": "Audio input unavailable (headless / PortAudio not initialized)"})
            return
        try:
            stream = sd.InputStream(samplerate=sr, channels=1, dtype="float32", blocksize=chunk_samples, callback=_callback)
            stream.start()
        except Exception as exc:
            await self.state.broadcast("alert", {"level": "warn", "title": "Microphone", "message": f"Audio input unavailable: {exc}"})
            return

        hands_free_vad = bool(aud.get("hands_free_vad_wake", True))
        always_listen_owner = bool(aud.get("always_listen_owner", True))
        wake_word_str = str(cfg.get("assistant", {}).get("wake_word", "oryon")).strip().lower()
        self._last_speaking_ts = 0.0
        self._last_lvl_emit = 0.0
        try:
            dev_info = sd.query_devices(kind="input")
            print(f"[MIC] Live input active: {dev_info.get('name', 'default')} @ {sr}Hz (always_listen={always_listen_owner})", flush=True)
        except Exception:
            print(f"[MIC] Live input active @ {sr}Hz", flush=True)
        if always_listen_owner:
            await self.state.set_state(AssistantState.LISTENING, reason="always_listen_ready")

        recording_chunks: list[np.ndarray] = []
        speech_started = False
        silence_ms = 0.0
        wake_ts = 0.0
        noise_floor = 0.0025  # adaptive ambient floor for zero-torch VAD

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

                # Auto-pause mic when the ORYON window is closed so it NEVER eavesdrops or speaks in other apps!
                if self._is_hud_connected is not None and not self._is_hud_connected():
                    if recording_chunks:
                        recording_chunks.clear()
                        speech_started = False
                        silence_ms = 0.0
                    continue

                if self.state.state == AssistantState.SPEAKING:
                    self._last_speaking_ts = time.perf_counter()
                    if recording_chunks:
                        recording_chunks.clear()
                        speech_started = False
                        silence_ms = 0.0
                    if half_duplex:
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
                    if not hands_free_vad:
                        continue
                    if half_duplex and (time.perf_counter() - self._last_speaking_ts) < 0.9:
                        continue

                # Echo cooldown across ALL listen states (prevents Realtek mic from hearing ORYON's own speakers!)
                if half_duplex and (time.perf_counter() - self._last_speaking_ts) < 0.9:
                    if recording_chunks:
                        recording_chunks.clear()
                        speech_started = False
                        silence_ms = 0.0
                    continue

                if self.state.state in (AssistantState.LISTENING, AssistantState.FOLLOW_UP, AssistantState.SLEEP):
                    rms = float(np.sqrt(np.mean(chunk**2)))
                    lvl = min(1.0, rms * 18.0)
                    self.state.audio_level = lvl
                    now_t = time.perf_counter()
                    if lvl > 0.03 or speech_started:
                        if now_t - self._last_lvl_emit >= 0.04:
                            self._last_lvl_emit = now_t
                            self._last_sent_nonzero_lvl = True
                            await self.state.broadcast("audio_level", {"level": round(lvl, 3), "source": "user"})
                    elif self._last_sent_nonzero_lvl and now_t - self._last_lvl_emit >= 0.05:
                        self._last_lvl_emit = now_t
                        self._last_sent_nonzero_lvl = False
                        self.state.audio_level = 0.0
                        await self.state.broadcast("audio_level", {"level": 0.0, "source": "idle"})

                    # Adaptive noise-floor tracking so laptop fans never false-trigger fast VAD
                    if not speech_started and rms < max(0.012, noise_floor * 2.2):
                        noise_floor = (noise_floor * 0.96) + (rms * 0.04)
                    dyn_thresh = max(0.008 if self.state.state == AssistantState.SLEEP else 0.0058, noise_floor * 3.1)
                    is_speech = rms > dyn_thresh
                    if vad is not None:
                        try:
                            torch_mod = getattr(self, "_torch", None)
                            if torch_mod is not None:
                                prob = float(vad(torch_mod.from_numpy(chunk), sr).item())
                                th = max(vad_threshold, 0.48) if self.state.state == AssistantState.SLEEP else vad_threshold
                                is_speech = prob >= th or rms > 0.025
                        except Exception:
                            pass

                    if is_speech:
                        if not speech_started:
                            if self.state.state == AssistantState.FOLLOW_UP:
                                await self.state.set_state(AssistantState.LISTENING, reason="followup_speech")
                            speech_started = True
                            if wake_ts == 0.0:
                                wake_ts = time.perf_counter()
                        recording_chunks.append(chunk)
                        silence_ms = 0.0
                    elif speech_started:
                        recording_chunks.append(chunk)
                        silence_ms += (chunk_samples / sr) * 1000.0

                    if speech_started:
                        total_samples = len(recording_chunks) * chunk_samples
                        if silence_ms >= vad_silence_ms or total_samples >= max_utterance_samples:
                            was_sleep = self.state.state == AssistantState.SLEEP
                            audio_arr = np.concatenate(recording_chunks)
                            recording_chunks.clear()
                            speech_started = False
                            silence_ms = 0.0
                            if len(audio_arr) >= int(sr * 0.25):
                                wake_ms = (time.perf_counter() - wake_ts) * 1000.0 if wake_ts else 0.0
                                wake_ts = 0.0
                                peak_v = float(np.max(np.abs(audio_arr)))
                                print(f"[MIC] Speech captured: {len(audio_arr)/sr:.2f}s peak={peak_v:.3f}", flush=True)
                                await self._dispatch_stt(
                                    audio_arr,
                                    sr,
                                    wake_ms=wake_ms,
                                    vad_ms=float(vad_silence_ms),
                                    hands_free_wake=was_sleep,
                                    always_listen_owner=always_listen_owner,
                                    wake_word=wake_word_str,
                                )
                                # Drain stale mic frames captured while STT/LLM/TTS ran so we never echo speaker output
                                while not q.empty():
                                    try:
                                        q.get_nowait()
                                    except asyncio.QueueEmpty:
                                        break
                                self._last_speaking_ts = time.perf_counter()
                            else:
                                wake_ts = 0.0
        finally:
            stream.stop()
            stream.close()
            if self._stt_client is not None:
                await self._stt_client.aclose()
                self._stt_client = None

    def stop(self) -> None:
        self._running = False

    async def _dispatch_stt(
        self,
        audio_arr: np.ndarray,
        sr: int,
        wake_ms: float,
        vad_ms: float,
        hands_free_wake: bool = False,
        always_listen_owner: bool = True,
        wake_word: str = "oryon",
    ) -> None:
        from audio.speaker_verify import verify_owner_voice

        buf = io.BytesIO()
        sf.write(buf, audio_arr, samplerate=sr, format="WAV")
        wav_bytes = buf.getvalue()

        idle_state = AssistantState.LISTENING if always_listen_owner else AssistantState.SLEEP
        cfg = load_config().get("network", {})
        stt_url = f"http://{cfg.get('host', '127.0.0.1')}:{int(cfg.get('stt_port', 8773))}/transcribe"
        await self.state.set_state(AssistantState.THINKING, reason="stt_transcribe")

        # Reset user mic level indicator cleanly while thinking/transcribing
        if self._last_sent_nonzero_lvl:
            self._last_sent_nonzero_lvl = False
            self.state.audio_level = 0.0
            await self.state.broadcast("audio_level", {"level": 0.0, "source": "idle"})

        if self._stt_client is None or self._stt_client.is_closed:
            self._stt_client = httpx.AsyncClient(
                timeout=60.0,
                limits=httpx.Limits(max_connections=8, max_keepalive_connections=4),
            )
        stt_client = self._stt_client

        # Run neural owner verification and STT in parallel (saves ~2.8-3.6s per turn; rejects before any action/reply!)
        # When ORYON_STT_PROVIDER=sarvam, call Saaras v4 Cloud (native Manglish codemix!) with automatic local :8773 fallback.
        async def _call_stt() -> dict[str, Any]:
            from tts.sarvam_client import get_sarvam_client, get_sarvam_stt_provider

            if get_sarvam_stt_provider() == "sarvam":
                try:
                    return await get_sarvam_client().transcribe_saaras(wav_bytes, language=self.state.language_override)
                except Exception as exc:
                    print(f"[STT] Sarvam Saaras failed, falling back to local :8773: {type(exc).__name__}: {exc}", flush=True)
            resp = await stt_client.post(
                stt_url,
                files={"audio": ("utterance.wav", wav_bytes, "audio/wav")},
                data={"language": self.state.language_override},
            )
            resp.raise_for_status()
            return resp.json()

        t0 = time.perf_counter()
        verify_task = asyncio.create_task(verify_owner_voice(wav_bytes, audio_arr, sr=sr))
        stt_task = asyncio.create_task(_call_stt())

        verify = await verify_task
        if not verify["allowed"]:
            stt_task.cancel()
            try:
                await stt_task
            except (asyncio.CancelledError, Exception):
                pass
            print(f"[MIC] Owner lock rejected: score={verify['score']:.3f} < {verify['threshold']:.3f} ({verify.get('method')})", flush=True)
            await self.state.broadcast(
                "alert",
                {
                    "level": "warn",
                    "title": "OWNER VOICE LOCK",
                    "message": f"Ignored non-owner speaker (similarity={verify['score']:.2f} < {verify['threshold']:.2f}). Only {verify['owner']} is authorized.",
                },
            )
            await self.state.broadcast("owner_voice_rejected", verify)
            await self.state.set_state(idle_state, reason="owner_voice_rejected")
            return
        print(f"[MIC] Owner lock accepted: score={verify['score']:.3f} ({verify.get('method')})", flush=True)
        await self.state.broadcast("owner_voice_accepted", verify)

        try:
            data = await stt_task
        except Exception as exc:
            err_msg = f"{type(exc).__name__}: {exc}".strip(": ")
            print(f"[MIC] STT error: {err_msg}", flush=True)
            await self.state.broadcast("alert", {"level": "warn", "title": "STT Error", "message": err_msg})
            await self.state.set_state(idle_state, reason="stt_error")
            return

        stt_ms = float(data.get("latency_ms", (time.perf_counter() - t0) * 1000.0))
        text = (data.get("text") or "").strip()
        lang = data.get("language", "en")
        print(f"[MIC] STT ({lang}, {stt_ms:.0f}ms): {text!r}", flush=True)
        if not text:
            await self.state.set_state(idle_state, reason="empty_transcript")
            return

        if hands_free_wake and not always_listen_owner:
            wake_aliases = (wake_word, "orion", "ഓറിയോൺ", "ഒറിയോൺ", "hey oryon")
            low = text.lower()
            if not any(w in low for w in wake_aliases):
                await self.state.set_state(idle_state, reason="no_wake_word")
                return
        await self.on_utterance(text, lang, {"wake_ms": wake_ms, "vad_ms": vad_ms, "stt_ms": stt_ms})
