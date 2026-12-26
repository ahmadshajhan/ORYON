"""Isolated STT FastAPI Worker (.venvs/stt) supporting IndicConformer, Malayalam Whisper, and English faster-whisper."""

from __future__ import annotations

from contextlib import asynccontextmanager
import io
import os
import sys
import threading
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


def _register_local_cuda_dlls() -> bool:
    """Reuse cuBLAS/cuDNN DLLs already installed inside ORYON's torch venvs (zero extra downloads)."""
    cands = [
        ROOT_DIR / ".venvs" / "core" / "Lib" / "site-packages" / "torch" / "lib",
        ROOT_DIR / ".venvs" / "tts-indicf5" / "Lib" / "site-packages" / "torch" / "lib",
        ROOT_DIR / ".venvs" / "tts-qwen3" / "Lib" / "site-packages" / "torch" / "lib",
    ]
    for lib_dir in cands:
        if (lib_dir / "cublas64_12.dll").exists():
            lib_str = str(lib_dir)
            if lib_str not in os.environ.get("PATH", ""):
                os.environ["PATH"] = f"{lib_str}{os.pathsep}{os.environ.get('PATH', '')}"
            if hasattr(os, "add_dll_directory"):
                try:
                    os.add_dll_directory(lib_str)
                except OSError:
                    pass
            return True
    return False


_HAS_CUDA_DLLS = _register_local_cuda_dlls()


def _get_en_model() -> Any:
    global _EN_MODEL
    if _EN_MODEL is None:
        from faster_whisper import WhisperModel

        cfg = load_config().get("stt", {})
        offline = os.environ.get("HF_HUB_OFFLINE", "").strip() == "1"
        n_threads = max(4, min(8, (os.cpu_count() or 8) // 2))
        model_name = cfg.get("english_model", "small.en")
        pref_dev = cfg.get("device_en", "cuda" if _HAS_CUDA_DLLS else "cpu")
        pref_ct = cfg.get("compute_type_en", "int8_float16" if pref_dev == "cuda" else "int8")
        attempts = [(pref_dev, pref_ct)]
        if pref_dev == "cuda":
            attempts.append(("cpu", cfg.get("compute_type", "int8")))
        last_err: Exception | None = None
        for dev, ct in attempts:
            try:
                kw = {"device": dev, "compute_type": ct, "local_files_only": True}
                if dev == "cpu":
                    kw["cpu_threads"] = n_threads
                _EN_MODEL = WhisperModel(model_name, **kw)
                print(f"[STT] faster-whisper {model_name} loaded on {dev} ({ct})", flush=True)
                break
            except Exception as exc:
                last_err = exc
                if not offline and dev == "cpu":
                    try:
                        _EN_MODEL = WhisperModel(model_name, device=dev, compute_type=ct, cpu_threads=n_threads)
                        print(f"[STT] faster-whisper {model_name} loaded on {dev} ({ct})", flush=True)
                        break
                    except Exception as exc2:
                        last_err = exc2
        if _EN_MODEL is None and last_err is not None:
            raise last_err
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
        from transformers import AutoModel

        _ensure_hf_token()
        cfg = load_config().get("stt", {})
        repo_id = cfg.get("malayalam_conformer", "ai4bharat/indic-conformer-600m-multilingual")
        offline = os.environ.get("HF_HUB_OFFLINE", "").strip() == "1"
        try:
            # Must pass repo_id (not filesystem local_dir) because indic-conformer's model_onnx validates repo_id.
            _ML_CONFORMER = AutoModel.from_pretrained(repo_id, trust_remote_code=True, local_files_only=True)
        except Exception:
            if offline:
                raise
            _ML_CONFORMER = AutoModel.from_pretrained(repo_id, trust_remote_code=True)
    return _ML_CONFORMER


def _warmup_models() -> None:
    try:
        en_m = _get_en_model()
        # Warm CUDA kernels for faster-whisper so first English/auto turn is ~150ms instead of ~4s
        try:
            list(en_m.transcribe(np.zeros(16000, dtype=np.float32), language="en", beam_size=1, temperature=0.0, without_timestamps=True, log_prob_threshold=None)[0])
        except Exception:
            pass
        if bool(load_config().get("stt", {}).get("warmup_malayalam", False)):
            cm = _get_ml_conformer()
            # Warm ONNX graph for IndicConformer so first Malayalam turn is ~0.9s instead of ~28s!
            try:
                import torch

                decoding = load_config().get("stt", {}).get("malayalam_conformer_decoding", "ctc")
                _ = cm(torch.zeros(1, 8000, dtype=torch.float32), "ml", decoding)
            except Exception:
                pass
            print("[STT] warmup complete (small.en CUDA + IndicConformer warm)", flush=True)
        else:
            print("[STT] warmup complete (small.en CUDA ready; IndicConformer lazy-load)", flush=True)
    except Exception as exc:
        print(f"[STT] warmup warn: {exc}", flush=True)


@asynccontextmanager
async def lifespan(_: FastAPI):
    _ensure_hf_token()
    threading.Thread(target=_warmup_models, daemon=True).start()
    yield


app.router.lifespan_context = lifespan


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

    try:
        lang = language.lower().strip()
        eng = engine.lower().strip()
        decoding = load_config().get("stt", {}).get("malayalam_conformer_decoding", "rnnt")
        data, sr = sf.read(io.BytesIO(raw), dtype="float32")
        if data.ndim > 1:
            data = data.mean(axis=1)
        if sr != 16000:
            n_out = max(1, int(round(len(data) * 16000 / sr)))
            data = np.interp(np.linspace(0, len(data) - 1, n_out), np.arange(len(data)), data).astype(np.float32)

        if eng == "indic_conformer" or (lang == "ml" and eng == "auto"):
            import torch

            wav_t = torch.from_numpy(np.asarray(data, dtype=np.float32)).unsqueeze(0)
            model = _get_ml_conformer()
            text = str(model(wav_t, "ml", decoding)).strip()
            detected = "ml"
        else:
            if lang == "en" and eng in ("auto", "faster_whisper"):
                model = _get_en_model()
                segs, _ = model.transcribe(
                    data,
                    language="en",
                    beam_size=1,
                    temperature=0.0,
                    condition_on_previous_text=False,
                    without_timestamps=True,
                    vad_filter=False,
                )
                text = " ".join(s.text.strip() for s in segs).strip()
                detected = "en"
            elif lang == "ml" or eng == "ml_whisper":
                model = _get_ml_whisper()
                segs, _ = model.transcribe(
                    data,
                    language="ml",
                    beam_size=1,
                    temperature=0.0,
                    condition_on_previous_text=False,
                    without_timestamps=True,
                    vad_filter=False,
                )
                text = " ".join(s.text.strip() for s in segs).strip()
                detected = "ml"
            else:
                model = _get_en_model()
                # Fast 4s probe with temperature=0.0 disables 6x retry loops on Malayalam (~10s -> ~1.5s)
                probe = data[: 16000 * 4]
                segs_iter, _ = model.transcribe(
                    probe,
                    language="en",
                    beam_size=1,
                    temperature=0.0,
                    condition_on_previous_text=False,
                    without_timestamps=True,
                    log_prob_threshold=None,
                    vad_filter=False,
                )
                segs = list(segs_iter)
                en_text = " ".join(s.text.strip() for s in segs).strip()
                mean_lp = (sum(s.avg_logprob for s in segs) / len(segs)) if segs else -9.0
                # Empirical threshold: clear/accented English scores around -0.2..-0.78; Malayalam scores <= -0.88 on small.en
                if en_text and mean_lp >= -0.78:
                    if len(data) > 16000 * 4:
                        segs_full, _ = model.transcribe(
                            data,
                            language="en",
                            beam_size=1,
                            temperature=0.0,
                            condition_on_previous_text=False,
                            without_timestamps=True,
                            vad_filter=False,
                        )
                        text = " ".join(s.text.strip() for s in segs_full).strip()
                    else:
                        text = en_text
                    detected = "en"
                else:
                    import torch

                    wav_t = torch.from_numpy(np.asarray(data, dtype=np.float32)).unsqueeze(0)
                    conformer = _get_ml_conformer()
                    text = str(conformer(wav_t, "ml", decoding)).strip()
                    detected = "ml"

        latency_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "text": nfc(text),
            "language": detected,
            "latency_ms": round(latency_ms, 1),
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"STT error: {exc}") from exc


if __name__ == "__main__":
    cfg = load_config().get("network", {})
    uvicorn.run(app, host=cfg.get("host", "127.0.0.1"), port=int(cfg.get("stt_port", 8773)))
