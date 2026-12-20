"""Isolated STT FastAPI Worker (.venvs/stt) supporting IndicConformer, Malayalam Whisper, and English faster-whisper."""

from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.config import get_hf_token, load_config  # noqa: E402
from core.memory import nfc  # noqa: E402


app = FastAPI(title="ORYON STT Worker", version="1.0.0")
_EN_MODEL: Any = None
_ML_WHISPER: Any = None
_ML_CONFORMER: Any = None


def _ensure_hf_token() -> None:
    if not os.environ.get("HF_TOKEN"):
        tok = get_hf_token()
        if tok:
            os.environ["HF_TOKEN"] = tok


def _get_en_model() -> Any:
    global _EN_MODEL
    if _EN_MODEL is None:
        from faster_whisper import WhisperModel

        cfg = load_config().get("stt", {})
        _EN_MODEL = WhisperModel(
            cfg.get("english_model", "small.en"),
            device=cfg.get("device_en", "cpu"),
            compute_type=cfg.get("compute_type", "int8"),
        )
    return _EN_MODEL


def _get_ml_whisper() -> Any:
    global _ML_WHISPER
    if _ML_WHISPER is None:
        from faster_whisper import WhisperModel
        from huggingface_hub import snapshot_download

        _ensure_hf_token()
        cfg = load_config().get("stt", {})
        repo_id = cfg.get("malayalam_whisper", "sajilck/whisper-small-malayalam-v2")
        try:
            local_dir = snapshot_download(
                repo_id,
                allow_patterns=["ct2-int8/*"],
                token=os.environ.get("HF_TOKEN"),
            )
            model_dir = Path(local_dir) / "ct2-int8"
            _ML_WHISPER = WhisperModel(
                str(model_dir),
                device=cfg.get("device_ml", "cpu"),
                compute_type=cfg.get("compute_type", "int8"),
            )
        except Exception:
            _ML_WHISPER = WhisperModel("small", device="cpu", compute_type="int8")
    return _ML_WHISPER


def _get_ml_conformer() -> Any:
    global _ML_CONFORMER
    if _ML_CONFORMER is None:
        from huggingface_hub import snapshot_download
        from transformers import AutoModel

        _ensure_hf_token()
        cfg = load_config().get("stt", {})
        repo_id = cfg.get("malayalam_conformer", "ai4bharat/indic-conformer-600m-multilingual")
        try:
            local_dir = snapshot_download(repo_id, local_files_only=True)
            _ML_CONFORMER = AutoModel.from_pretrained(local_dir, trust_remote_code=True, local_files_only=True)
        except Exception:
            _ML_CONFORMER = AutoModel.from_pretrained(repo_id, trust_remote_code=True)
    return _ML_CONFORMER


@app.on_event("startup")
def startup_event() -> None:
    _ensure_hf_token()
    try:
        _get_en_model()
        _get_ml_conformer()
        print("[STT] warmup complete (small.en + IndicConformer)", flush=True)
    except Exception as exc:
        print(f"[STT] startup warn: {exc}", flush=True)


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "en_loaded": _EN_MODEL is not None,
        "ml_whisper_loaded": _ML_WHISPER is not None,
        "ml_conformer_loaded": _ML_CONFORMER is not None,
    }


@app.post("/transcribe")
async def transcribe(
    audio: UploadFile = File(...),
    language: str = Form("auto"),
    engine: str = Form("auto"),
) -> dict[str, Any]:
    raw = await audio.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Empty audio upload")

    _ensure_hf_token()
    t0 = time.perf_counter()

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tf.write(raw)
        wav_path = tf.name

    try:
        lang = language.lower().strip()
        eng = engine.lower().strip()
        decoding = load_config().get("stt", {}).get("malayalam_conformer_decoding", "rnnt")
        if eng == "indic_conformer" or (lang == "ml" and eng == "auto"):
            import torch

            data, sr = sf.read(wav_path, dtype="float32")
            if data.ndim > 1:
                data = data.mean(axis=1)
            if sr != 16000:
                n_out = max(1, int(round(len(data) * 16000 / sr)))
                data = np.interp(np.linspace(0, len(data) - 1, n_out), np.arange(len(data)), data).astype(np.float32)
            wav_t = torch.from_numpy(np.asarray(data, dtype=np.float32)).unsqueeze(0)
            model = _get_ml_conformer()
            text = str(model(wav_t, "ml", decoding)).strip()
            detected = "ml"
        else:
            data, sr = sf.read(wav_path, dtype="float32")
            if data.ndim > 1:
                data = data.mean(axis=1)
            if sr != 16000:
                n_out = max(1, int(round(len(data) * 16000 / sr)))
                data = np.interp(np.linspace(0, len(data) - 1, n_out), np.arange(len(data)), data).astype(np.float32)

            if lang == "en" and eng in ("auto", "faster_whisper"):
                model = _get_en_model()
                segs, _ = model.transcribe(data, language="en", beam_size=2, vad_filter=True)
                text = " ".join(s.text.strip() for s in segs).strip()
                detected = "en"
            elif lang == "ml" or eng == "ml_whisper":
                model = _get_ml_whisper()
                segs, _ = model.transcribe(data, language="ml", beam_size=3, vad_filter=True)
                text = " ".join(s.text.strip() for s in segs).strip()
                detected = "ml"
            else:
                model = _get_en_model() if lang == "en" else _get_ml_whisper()
                segs, info = model.transcribe(data, beam_size=2, vad_filter=True)
                text = " ".join(s.text.strip() for s in segs).strip()
                detected = getattr(info, "language", "en") or "en"

        latency_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "text": nfc(text),
            "language": detected,
            "latency_ms": round(latency_ms, 1),
        }
    finally:
        try:
            os.unlink(wav_path)
        except OSError:
            pass


if __name__ == "__main__":
    cfg = load_config().get("network", {})
    uvicorn.run(app, host=cfg.get("host", "127.0.0.1"), port=int(cfg.get("stt_port", 8773)))
