"""Isolated Qwen3-TTS (+ Kokoro fallback) English Voice Cloning FastAPI Worker (.venvs/tts-qwen3)."""

from __future__ import annotations

import hashlib
import io
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
import torch
import uvicorn
from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.config import get_hf_token, load_config  # noqa: E402


class TTSRequest(BaseModel):
    text: str
    engine: str = "qwen3"  # qwen3 | kokoro
    language: str = "English"
    ref_audio_path: str | None = None
    ref_text: str | None = None


app = FastAPI(title="ORYON Qwen3-TTS Worker", version="1.0.0")
_QWEN_MODEL: Any = None
_LOAD_LOCK = threading.Lock()
_WARMED_UP: bool = False
_PROMPT_CACHE: dict[str, Any] = {}
_KOKORO: Any = None
_DEVICE: str = "cuda:0" if torch.cuda.is_available() else "cpu"
_CACHE_DIR = ROOT_DIR / "data" / "tts_cache" / "qwen3"
_CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _ensure_hf_token() -> None:
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    if not os.environ.get("HF_TOKEN"):
        tok = get_hf_token()
        if tok:
            os.environ["HF_TOKEN"] = tok


def _load_qwen() -> Any:
    global _QWEN_MODEL
    if _QWEN_MODEL is not None:
        return _QWEN_MODEL
    with _LOAD_LOCK:
        if _QWEN_MODEL is not None:
            return _QWEN_MODEL
        _ensure_hf_token()
        from huggingface_hub import snapshot_download
        from qwen_tts import Qwen3TTSModel

        cfg = load_config().get("tts", {})
        model_id = cfg.get("qwen3_model", "Qwen/Qwen3-TTS-12Hz-0.6B-Base")
        try:
            load_target = snapshot_download(model_id, local_files_only=True)
        except Exception:
            load_target = model_id
        t0 = time.perf_counter()
        dtype = torch.bfloat16 if torch.cuda.is_available() else torch.float32
        attn_impl = "sdpa"
        try:
            import flash_attn  # noqa: F401
            attn_impl = "flash_attention_2"
        except ImportError:
            pass

        _QWEN_MODEL = Qwen3TTSModel.from_pretrained(
            load_target,
            device_map=_DEVICE,
            dtype=dtype,
            attn_implementation=attn_impl,
        )
        print(f"[Qwen3-TTS] loaded {model_id} on {_DEVICE} ({attn_impl}) in {time.perf_counter() - t0:.2f}s", flush=True)
        return _QWEN_MODEL


def _default_ref() -> tuple[str, str]:
    cfg = load_config().get("tts", {})
    ref_wav = ROOT_DIR / cfg.get("ref_audio_en", "data/voices/user_en.wav")
    ref_txt_path = ROOT_DIR / cfg.get("ref_text_en_file", "data/voices/user_en.txt")
    ref_txt = ref_txt_path.read_text(encoding="utf-8").strip() if ref_txt_path.exists() else ""
    return str(ref_wav), ref_txt


def _load_master_embedding(device: Any, dtype: Any, match_norm: float | None = None) -> torch.Tensor | None:
    emb_path = ROOT_DIR / "data" / "voices" / "ahmad_speaker_embedding.npy"
    if not emb_path.exists():
        return None
    arr = np.load(str(emb_path)).astype(np.float32).reshape(-1)
    norm = float(np.linalg.norm(arr))
    if norm < 1e-6:
        return None
    if match_norm and match_norm > 0:
        arr = (arr / norm) * match_norm
    return torch.from_numpy(arr).to(device=device, dtype=dtype)


def _get_or_create_prompt(model: Any, ref_audio: str, ref_text: str) -> Any:
    master_path = ROOT_DIR / "data" / "voices" / "ahmad_speaker_embedding.npy"
    m_mtime = int(master_path.stat().st_mtime) if master_path.exists() else 0
    mtime = int(Path(ref_audio).stat().st_mtime)
    key = f"{ref_audio}:{mtime}:{m_mtime}:{ref_text}"
    if key not in _PROMPT_CACHE:
        items = model.create_voice_clone_prompt(
            ref_audio=ref_audio,
            ref_text=ref_text,
            x_vector_only_mode=not bool(ref_text.strip()),
        )
        # Fuse per-clip embedding with multi-minute averaged Master Ahmad embedding for rock-solid voice identity
        default_en = str((ROOT_DIR / load_config().get("tts", {}).get("ref_audio_en", "data/voices/user_en.wav")).resolve())
        if items and Path(ref_audio).resolve() == Path(default_en) and master_path.exists():
            clip_emb = items[0].ref_spk_embedding
            clip_norm = float(torch.linalg.norm(clip_emb.float()).item())
            master_emb = _load_master_embedding(clip_emb.device, clip_emb.dtype, match_norm=clip_norm)
            if master_emb is not None and master_emb.shape == clip_emb.shape:
                fused = 0.45 * clip_emb.float() + 0.55 * master_emb.float()
                fused = (fused / torch.clamp(torch.linalg.norm(fused), min=1e-6)) * clip_norm
                items[0].ref_spk_embedding = fused.to(dtype=clip_emb.dtype)
        _PROMPT_CACHE[key] = items
    return _PROMPT_CACHE[key]


def _background_warmup() -> None:
    global _WARMED_UP
    try:
        model = _load_qwen()
        ref_wav, ref_txt = _default_ref()
        if Path(ref_wav).exists():
            prompt = _get_or_create_prompt(model, ref_wav, ref_txt)
            model.generate_voice_clone(text="Systems online.", language="English", voice_clone_prompt=prompt)
        _WARMED_UP = True
        print("[Qwen3-TTS] warmup complete", flush=True)
    except Exception as exc:
        print(f"[Qwen3-TTS] startup defer/warn: {exc}", flush=True)


@app.on_event("startup")
def startup_event() -> None:
    threading.Thread(target=_background_warmup, daemon=True).start()


@app.get("/health")
def health() -> dict[str, Any]:
    vram_mb = round(torch.cuda.memory_allocated(0) / (1024 * 1024), 1) if torch.cuda.is_available() else 0.0
    return {
        "ok": True,
        "engine": "qwen3-tts",
        "device": _DEVICE,
        "loaded": _QWEN_MODEL is not None,
        "warmed": _WARMED_UP,
        "vram_allocated_mb": vram_mb,
    }


@app.post("/tts")
def synthesize(req: TTSRequest) -> Response:
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Empty text")

    if req.engine == "kokoro":
        return _synthesize_kokoro(text)

    def_wav, def_txt = _default_ref()
    ref_audio = req.ref_audio_path or def_wav
    ref_text = req.ref_text if req.ref_text is not None else def_txt
    if not Path(ref_audio).exists():
        raise HTTPException(status_code=400, detail=f"English reference audio missing: {ref_audio}. Run `oryon enroll-voice` first.")

    mtime = int(Path(ref_audio).stat().st_mtime)
    master_path = ROOT_DIR / "data" / "voices" / "ahmad_speaker_embedding.npy"
    m_mtime = int(master_path.stat().st_mtime) if master_path.exists() else 0
    cache_key = hashlib.sha256(f"qwen3|{text}|{ref_audio}|{mtime}|{m_mtime}|{ref_text}".encode("utf-8")).hexdigest()[:24]
    cached_wav = _CACHE_DIR / f"{cache_key}.wav"
    if cached_wav.exists():
        return Response(content=cached_wav.read_bytes(), media_type="audio/wav", headers={"X-Cache": "HIT", "X-Synth-Ms": "1.0"})

    model = _load_qwen()
    prompt_items = _get_or_create_prompt(model, ref_audio, ref_text)
    t0 = time.perf_counter()
    wavs, sr = model.generate_voice_clone(
        text=text,
        language=req.language,
        voice_clone_prompt=prompt_items,
        max_new_tokens=1024,
        do_sample=True,
        temperature=0.68,
        top_p=0.88,
        repetition_penalty=1.08,
    )
    arr = np.asarray(wavs[0], dtype=np.float32)
    buf = io.BytesIO()
    sf.write(buf, arr, samplerate=sr, format="WAV")
    wav_bytes = buf.getvalue()
    cached_wav.write_bytes(wav_bytes)
    synth_ms = (time.perf_counter() - t0) * 1000.0
    dur_s = len(arr) / float(sr)
    rtf = (synth_ms / 1000.0) / max(dur_s, 1e-3)
    return Response(
        content=wav_bytes,
        media_type="audio/wav",
        headers={
            "X-Cache": "MISS",
            "X-Synth-Ms": f"{synth_ms:.1f}",
            "X-Audio-Sec": f"{dur_s:.2f}",
            "X-RTF": f"{rtf:.3f}",
        },
    )


def _synthesize_kokoro(text: str) -> Response:
    global _KOKORO
    try:
        from kokoro import KPipeline
    except ImportError as exc:
        raise HTTPException(status_code=501, detail=f"Kokoro not installed in tts-qwen3 venv: {exc}")
    if _KOKORO is None:
        _KOKORO = KPipeline(lang_code="a")
    t0 = time.perf_counter()
    chunks = [audio for _, _, audio in _KOKORO(text, voice="am_michael")]
    arr = np.concatenate(chunks) if chunks else np.zeros(1, dtype=np.float32)
    buf = io.BytesIO()
    sf.write(buf, arr.astype(np.float32), samplerate=24000, format="WAV")
    synth_ms = (time.perf_counter() - t0) * 1000.0
    return Response(
        content=buf.getvalue(),
        media_type="audio/wav",
        headers={"X-Cache": "MISS", "X-Synth-Ms": f"{synth_ms:.1f}", "X-Engine": "kokoro"},
    )


def _extract_emb_from_bytes(raw_bytes: bytes) -> np.ndarray:
    import librosa

    model = _load_qwen()
    audio, sr = sf.read(io.BytesIO(raw_bytes), dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    target_sr = int(model.model.speaker_encoder_sample_rate)
    if sr != target_sr:
        audio = librosa.resample(y=audio.astype(np.float32), orig_sr=int(sr), target_sr=target_sr)
    with torch.inference_mode():
        emb = model.model.extract_speaker_embedding(audio=audio.astype(np.float32), sr=target_sr)
    vec = emb.detach().float().cpu().numpy().reshape(-1)
    nrm = float(np.linalg.norm(vec))
    return (vec / nrm) if nrm > 1e-8 else vec


@app.post("/speaker/embedding")
async def speaker_embedding(request: Request) -> dict[str, Any]:
    raw = await request.body()
    if not raw:
        raise HTTPException(status_code=400, detail="Empty audio body")
    vec = _extract_emb_from_bytes(raw)
    return {"dim": int(len(vec)), "embedding": [round(float(x), 6) for x in vec.tolist()]}


@app.post("/speaker/verify")
async def speaker_verify(request: Request, threshold: float = 0.955) -> dict[str, Any]:
    raw = await request.body()
    if not raw:
        raise HTTPException(status_code=400, detail="Empty audio body")
    emb_path = ROOT_DIR / "data" / "voices" / "ahmad_speaker_embedding.npy"
    if not emb_path.exists():
        return {"similarity": 1.0, "allowed": True, "threshold": threshold, "enrolled": False}
    probe = _extract_emb_from_bytes(raw)
    master = np.load(str(emb_path)).astype(np.float32).reshape(-1)
    master = master / max(float(np.linalg.norm(master)), 1e-8)
    raw_cos = float(np.dot(probe, master))
    sim = max(0.0, min(1.0, (raw_cos + 1.0) * 0.5)) if raw_cos < 0 else min(1.0, raw_cos)
    return {"similarity": round(sim, 4), "raw_cosine": round(raw_cos, 4), "allowed": sim >= threshold, "threshold": threshold, "enrolled": True}


if __name__ == "__main__":
    cfg = load_config().get("network", {})
    uvicorn.run(app, host=cfg.get("host", "127.0.0.1"), port=int(cfg.get("tts_qwen_port", 8772)))
