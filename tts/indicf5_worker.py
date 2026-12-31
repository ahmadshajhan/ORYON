"""Isolated IndicF5 Malayalam Voice Cloning FastAPI Worker (.venvs/tts-indicf5)."""

from __future__ import annotations

import gc
import hashlib
import io
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("TORCH_COMPILE_DISABLE", "1")
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "max_split_size_mb:128")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception as exc:
        sys.stderr.write(f"[indicf5_worker] UTF-8 reconfigure skipped: {exc}\n")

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
_SYNTH_LOCK = threading.Lock()
_REF_CACHE: dict[str, tuple[str, str]] = {}
_WARMED_UP: bool = False
_DEVICE: str = "cuda" if torch.cuda.is_available() else "cpu"
if _DEVICE == "cuda":
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
    torch.backends.cudnn.benchmark = True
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
        # Must pass repo_id (not filesystem local_dir) because IndicF5 __init__ calls hf_hub_download(config.name_or_path)
        try:
            model = AutoModel.from_pretrained("ai4bharat/IndicF5", trust_remote_code=True, local_files_only=True)
        except Exception:
            model = AutoModel.from_pretrained("ai4bharat/IndicF5", trust_remote_code=True)
        if _DEVICE == "cuda":
            model = model.to("cuda")
            # Keep Vocos iSTFT in float32 (ComplexHalf produces NaN/constant waveforms)
            if hasattr(model, "vocoder"):
                model.vocoder = model.vocoder.float()
        model.eval()
        _MODEL = model
        gc.collect()
        if _DEVICE == "cuda":
            torch.cuda.empty_cache()
        print(f"[IndicF5] loaded on {_DEVICE} in {time.perf_counter() - t0:.2f}s", flush=True)
        return _MODEL


def _default_ref() -> tuple[str, str]:
    cfg = load_config().get("tts", {})
    ref_wav = ROOT_DIR / cfg.get("ref_audio_ml", "data/voices/user_ml.wav")
    ref_txt_path = ROOT_DIR / cfg.get("ref_text_ml_file", "data/voices/user_ml.txt")
    ref_txt = ref_txt_path.read_text(encoding="utf-8").strip() if ref_txt_path.exists() else ""
    return str(ref_wav), ref_txt


def _get_preprocessed_ref(ref_audio: str, ref_text: str) -> tuple[str, str]:
    mtime = int(Path(ref_audio).stat().st_mtime)
    key = f"{ref_audio}|{mtime}|{ref_text}"
    if key not in _REF_CACHE:
        from f5_tts.infer.utils_infer import preprocess_ref_audio_text

        proc_audio, proc_text = preprocess_ref_audio_text(ref_audio, ref_text, device=_DEVICE)
        _REF_CACHE[key] = (proc_audio, proc_text)
    return _REF_CACHE[key]


def _synth_fast(model: Any, text: str, ref_audio: str, ref_text: str, cfg_strength: float = 2.0, nfe_step: int = 10) -> np.ndarray:
    from f5_tts.infer.utils_infer import infer_process

    proc_audio, proc_text = _get_preprocessed_ref(ref_audio, ref_text)
    use_bf16 = bool(load_config().get("tts", {}).get("indicf5_bf16", True)) and _DEVICE == "cuda" and torch.cuda.is_bf16_supported()
    with _SYNTH_LOCK, torch.inference_mode():
        if use_bf16:
            with torch.amp.autocast("cuda", dtype=torch.bfloat16):
                audio, _, _ = infer_process(
                    proc_audio,
                    proc_text,
                    text,
                    model.ema_model,
                    model.vocoder,
                    mel_spec_type="vocos",
                    nfe_step=nfe_step,
                    cfg_strength=cfg_strength,
                    sway_sampling_coef=-1.0,
                    speed=float(getattr(model.config, "speed", 1.0)),
                    device=model.device,
                )
        else:
            audio, _, _ = infer_process(
                proc_audio,
                proc_text,
                text,
                model.ema_model,
                model.vocoder,
                mel_spec_type="vocos",
                nfe_step=nfe_step,
                cfg_strength=cfg_strength,
                sway_sampling_coef=-1.0,
                speed=float(getattr(model.config, "speed", 1.0)),
                device=model.device,
            )
    arr = np.asarray(audio, dtype=np.float32).reshape(-1)
    if arr.size > 0:
        peak = float(np.max(np.abs(arr)))
        if peak > 1e-5:
            rms = float(np.sqrt(np.mean(arr**2)))
            target_rms = 0.1
            gain = min(target_rms / max(rms, 1e-5), 0.92 / peak)
            arr = arr * gain
    return arr


def _background_warmup() -> None:
    global _WARMED_UP
    try:
        m = _load_model()
        ref_wav, ref_txt = _default_ref()
        nfe_step = int(load_config().get("tts", {}).get("indicf5_nfe_step", 10))
        if Path(ref_wav).exists() and ref_txt:
            mtime = int(Path(ref_wav).stat().st_mtime)
            ref_name = Path(ref_wav).name
            _get_preprocessed_ref(ref_wav, ref_txt)
            # Warm ONLY 1 short phrase so startup completes in ~20s instead of regenerating 8 phrases
            phrase = "നമസ്കാരം"
            cache_key = hashlib.sha256(f"indic_v3_bf16|{nfe_step}|{phrase}|{ref_name}|{mtime}|{ref_txt}".encode("utf-8")).hexdigest()[:24]
            cached_wav = _CACHE_DIR / f"{cache_key}.wav"
            arr = _synth_fast(m, phrase, ref_wav, ref_txt, nfe_step=nfe_step)
            if not cached_wav.exists():
                buf = io.BytesIO()
                sf.write(buf, arr, samplerate=24000, format="WAV")
                cached_wav.write_bytes(buf.getvalue())
        gc.collect()
        if _DEVICE == "cuda":
            torch.cuda.empty_cache()
        _WARMED_UP = True
        print(f"[IndicF5] warmup complete (cuda bf16, nfe_step={nfe_step}, phrases cached)", flush=True)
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
    ref_name = Path(ref_audio).name
    nfe_step = int(load_config().get("tts", {}).get("indicf5_nfe_step", 10))
    cache_key = hashlib.sha256(f"indic_v3_bf16|{nfe_step}|{text}|{ref_name}|{mtime}|{ref_text}".encode("utf-8")).hexdigest()[:24]
    cached_wav = _CACHE_DIR / f"{cache_key}.wav"
    if cached_wav.exists():
        print(f"[IndicF5] CACHE HIT: {ascii(text[:40])}", flush=True)
        return Response(content=cached_wav.read_bytes(), media_type="audio/wav", headers={"X-Cache": "HIT", "X-Synth-Ms": "1.0"})

    model = _load_model()
    t0 = time.perf_counter()
    arr = _synth_fast(model, text, ref_audio, ref_text, cfg_strength=req.cfg_strength, nfe_step=nfe_step)

    buf = io.BytesIO()
    sf.write(buf, arr, samplerate=24000, format="WAV")
    wav_bytes = buf.getvalue()
    cached_wav.write_bytes(wav_bytes)
    synth_ms = (time.perf_counter() - t0) * 1000.0
    dur_s = len(arr) / 24000.0
    rtf = (synth_ms / 1000.0) / max(dur_s, 1e-3)
    print(f"[IndicF5] synth MISS {synth_ms:.0f}ms ({dur_s:.2f}s audio, RTF={rtf:.2f}): {ascii(text[:40])}", flush=True)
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
