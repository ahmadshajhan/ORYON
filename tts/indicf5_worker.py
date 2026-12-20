"""Isolated IndicF5 Malayalam Voice Cloning FastAPI Worker (.venvs/tts-indicf5)."""

from __future__ import annotations

import hashlib
import io
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("TORCH_COMPILE_DISABLE", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

import numpy as np
import soundfile as sf
import torch
import uvicorn
from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.config import get_hf_token, load_config  # noqa: E402


class TTSRequest(BaseModel):
    text: str
    ref_audio_path: str | None = None
    ref_text: str | None = None
    cfg_strength: float = 2.0


app = FastAPI(title="ORYON IndicF5 Worker", version="1.0.0")
_MODEL: Any = None
_LOAD_LOCK = threading.Lock()
_WARMED_UP: bool = False
_DEVICE: str = "cuda" if torch.cuda.is_available() else "cpu"
_CACHE_DIR = ROOT_DIR / "data" / "tts_cache" / "indicf5"
_CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _ensure_hf_token() -> None:
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    if not os.environ.get("HF_TOKEN"):
        tok = get_hf_token()
        if tok:
            os.environ["HF_TOKEN"] = tok
    if sys.platform == "win32":
        local_ff = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "FFmpeg"
        if local_ff.exists():
            for exe in local_ff.rglob("ffmpeg.exe"):
                if str(exe.parent) not in os.environ.get("PATH", ""):
                    os.environ["PATH"] = f"{exe.parent}{os.pathsep}{os.environ.get('PATH', '')}"
                break


def _patch_torchaudio_load() -> None:
    """Use soundfile directly when torchcodec FFmpeg shared DLLs are unavailable."""
    import torchaudio

    orig_load = torchaudio.load

    def _safe_load(uri: Any, *args: Any, **kwargs: Any) -> tuple[torch.Tensor, int]:
        try:
            data, sr = sf.read(str(uri), dtype="float32", always_2d=True)
            # soundfile returns (frames, channels); torchaudio expects (channels, frames)
            return torch.from_numpy(data.T.copy()), int(sr)
        except Exception:
            return orig_load(uri, *args, **kwargs)

    torchaudio.load = _safe_load


def _load_model() -> Any:
    global _MODEL
    if _MODEL is not None:
        return _MODEL
    with _LOAD_LOCK:
        if _MODEL is not None:
            return _MODEL
        _ensure_hf_token()
        _patch_torchaudio_load()
        from huggingface_hub import snapshot_download
        from transformers import AutoModel

        t0 = time.perf_counter()
        try:
            local_dir = snapshot_download("ai4bharat/IndicF5", local_files_only=True)
            model = AutoModel.from_pretrained(local_dir, trust_remote_code=True, local_files_only=True)
        except Exception:
            model = AutoModel.from_pretrained("ai4bharat/IndicF5", trust_remote_code=True)
        if _DEVICE == "cuda":
            model = model.to("cuda")
            # Keep Vocos iSTFT in float32 (ComplexHalf produces NaN/constant waveforms)
            if hasattr(model, "vocoder"):
                model.vocoder = model.vocoder.float()
        model.eval()
        _MODEL = model
        print(f"[IndicF5] loaded on {_DEVICE} in {time.perf_counter() - t0:.2f}s", flush=True)
        return _MODEL


def _default_ref() -> tuple[str, str]:
    cfg = load_config().get("tts", {})
    ref_wav = ROOT_DIR / cfg.get("ref_audio_ml", "data/voices/user_ml.wav")
    ref_txt_path = ROOT_DIR / cfg.get("ref_text_ml_file", "data/voices/user_ml.txt")
    ref_txt = ref_txt_path.read_text(encoding="utf-8").strip() if ref_txt_path.exists() else ""
    return str(ref_wav), ref_txt


def _background_warmup() -> None:
    global _WARMED_UP
    try:
        m = _load_model()
        ref_wav, ref_txt = _default_ref()
        if Path(ref_wav).exists() and ref_txt:
            with torch.inference_mode():
                m("നമസ്കാരം", ref_audio_path=ref_wav, ref_text=ref_txt)
        _WARMED_UP = True
        print("[IndicF5] warmup complete", flush=True)
    except Exception as exc:
        print(f"[IndicF5] startup defer/warn: {exc}", flush=True)


@app.on_event("startup")
def startup_event() -> None:
    threading.Thread(target=_background_warmup, daemon=True).start()


@app.get("/health")
def health() -> dict[str, Any]:
    vram_mb = round(torch.cuda.memory_allocated(0) / (1024 * 1024), 1) if _DEVICE == "cuda" else 0.0
    return {
        "ok": True,
        "engine": "indicf5",
        "device": _DEVICE,
        "loaded": _MODEL is not None,
        "warmed": _WARMED_UP,
        "vram_allocated_mb": vram_mb,
    }


@app.post("/tts")
def synthesize(req: TTSRequest) -> Response:
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Empty text")

    def_wav, def_txt = _default_ref()
    ref_audio = req.ref_audio_path or def_wav
    ref_text = req.ref_text or def_txt
    if not Path(ref_audio).exists():
        raise HTTPException(status_code=400, detail=f"Reference audio missing: {ref_audio}. Run `oryon enroll-voice` first.")
    if not ref_text:
        raise HTTPException(status_code=400, detail="Reference transcript missing.")

    mtime = int(Path(ref_audio).stat().st_mtime)
    cache_key = hashlib.sha256(f"{text}|{ref_audio}|{mtime}|{ref_text}".encode("utf-8")).hexdigest()[:24]
    cached_wav = _CACHE_DIR / f"{cache_key}.wav"
    if cached_wav.exists():
        return Response(content=cached_wav.read_bytes(), media_type="audio/wav", headers={"X-Cache": "HIT", "X-Synth-Ms": "1.0"})

    model = _load_model()
    t0 = time.perf_counter()
    with torch.inference_mode():
        audio = model(text, ref_audio_path=ref_audio, ref_text=ref_text)

    arr = np.asarray(audio)
    if arr.dtype == np.int16:
        arr = arr.astype(np.float32) / 32768.0
    else:
        arr = arr.astype(np.float32)

    buf = io.BytesIO()
    sf.write(buf, arr, samplerate=24000, format="WAV")
    wav_bytes = buf.getvalue()
    cached_wav.write_bytes(wav_bytes)
    synth_ms = (time.perf_counter() - t0) * 1000.0
    dur_s = len(arr) / 24000.0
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


if __name__ == "__main__":
    cfg = load_config().get("network", {})
    uvicorn.run(app, host=cfg.get("host", "127.0.0.1"), port=int(cfg.get("tts_indic_port", 8771)))
