"""Calibrate Master Owner Speaker Embedding, test Voice Cloning fidelity, and tune Owner-Lock thresholds.

Runs inside `.venvs/tts-qwen3` (which has PyTorch cu128, Qwen3-TTS, soundfile, librosa).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import librosa
import numpy as np
import soundfile as sf
import torch

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.config import load_config  # noqa: E402


VOICES_DIR = ROOT_DIR / "data" / "voices"
SEGMENTS_DIR = VOICES_DIR / "ahmad_dataset" / "segments"
EMB_OUT = VOICES_DIR / "ahmad_speaker_embedding.npy"
CALIBRATION_REPORT = VOICES_DIR / "calibration_report.json"


def _cos_sim(a: np.ndarray, b: np.ndarray) -> float:
    a = a.reshape(-1).astype(np.float32)
    b = b.reshape(-1).astype(np.float32)
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na < 1e-8 or nb < 1e-8:
        return 0.0
    raw = float(np.dot(a / na, b / nb))
    return max(0.0, min(1.0, (raw + 1.0) * 0.5)) if raw < 0 else min(1.0, raw)


def extract_embedding(model: Any, wav_path: Path) -> np.ndarray:
    audio, sr = sf.read(str(wav_path), dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    target_sr = int(model.model.speaker_encoder_sample_rate)
    if sr != target_sr:
        audio = librosa.resample(y=audio.astype(np.float32), orig_sr=int(sr), target_sr=target_sr)
    with torch.inference_mode():
        emb = model.model.extract_speaker_embedding(audio=audio.astype(np.float32), sr=target_sr)
    vec = emb.detach().float().cpu().numpy().reshape(-1)
    return vec / max(float(np.linalg.norm(vec)), 1e-8)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-count", type=int, default=45, help="Segments used for centroid (rest held out)")
    args = parser.parse_args()

    from huggingface_hub import snapshot_download
    from qwen_tts import Qwen3TTSModel

    cfg = load_config()
    model_id = cfg.get("tts", {}).get("qwen3_model", "Qwen/Qwen3-TTS-12Hz-0.6B-Base")
    try:
        load_target = snapshot_download(model_id, local_files_only=True)
    except Exception:
        load_target = model_id
    dtype = torch.bfloat16 if torch.cuda.is_available() else torch.float32
    device = "cuda:0" if torch.cuda.is_available() else "cpu"

    print(f"[Calibrate] Loading {model_id} on {device}...", flush=True)
    model = Qwen3TTSModel.from_pretrained(load_target, device_map=device, dtype=dtype, attn_implementation="sdpa")

    all_segs = [p for p in sorted(SEGMENTS_DIR.glob("ahmad_*.wav")) if p.name != "ahmad_000.wav"]
    if len(all_segs) < 5:
        raise RuntimeError(f"Expected segmented WAVs in {SEGMENTS_DIR}, found {len(all_segs)}")

    train_segs = all_segs[: min(args.train_count, max(3, len(all_segs) - 5))]
    heldout_segs = all_segs[len(train_segs) :]

    train_vecs = [extract_embedding(model, p) for p in train_segs]
    master = np.mean(np.stack(train_vecs, axis=0), axis=0)
    master = master / max(float(np.linalg.norm(master)), 1e-8)
    EMB_OUT.parent.mkdir(parents=True, exist_ok=True)
    np.save(str(EMB_OUT), master.astype(np.float32))
    print(f"[Calibrate] Saved Master Owner Embedding ({len(train_vecs)} clips, dim={len(master)}) -> {EMB_OUT}", flush=True)

    # Measure held-out genuine Ahmad scores vs Kokoro impostor baseline
    heldout_scores = [_cos_sim(extract_embedding(model, p), master) for p in heldout_segs]
    kokoro_path = ROOT_DIR / "data" / "tts_ab_samples" / "smoke_kokoro.wav"
    impostor_score = _cos_sim(extract_embedding(model, kokoro_path), master) if kokoro_path.exists() else 0.0

    # Measure synthesized EN clone similarity (zero-shot vs Master-fused)
    en_wav = VOICES_DIR / "user_en.wav"
    en_txt_p = VOICES_DIR / "user_en.txt"
    en_txt = en_txt_p.read_text(encoding="utf-8").strip() if en_txt_p.exists() else ""
    probe_text = "Systems online, Ahmad. All local controls and alerts are active in your voice."

    t0 = time.perf_counter()
    use_xvec = bool(cfg.get("tts", {}).get("qwen3_x_vector_only", True))
    items_fused = model.create_voice_clone_prompt(ref_audio=str(en_wav), ref_text="" if use_xvec else en_txt, x_vector_only_mode=use_xvec)
    clip_norm = float(torch.linalg.norm(items_fused[0].ref_spk_embedding.float()).item())
    m_t = torch.from_numpy((master * clip_norm).astype(np.float32)).to(items_fused[0].ref_spk_embedding.device, items_fused[0].ref_spk_embedding.dtype)
    fused = 0.45 * items_fused[0].ref_spk_embedding.float() + 0.55 * m_t.float()
    items_fused[0].ref_spk_embedding = ((fused / torch.clamp(torch.linalg.norm(fused), min=1e-6)) * clip_norm).to(items_fused[0].ref_spk_embedding.dtype)

    wavs, sr = model.generate_voice_clone(
        text=probe_text,
        language="English",
        voice_clone_prompt=items_fused,
        max_new_tokens=384,
        do_sample=True,
        temperature=0.65,
        top_p=0.88,
        repetition_penalty=1.08,
    )
    out_en = ROOT_DIR / "data" / "tts_ab_samples" / "ahmad_verified_en.wav"
    out_en.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_en), np.asarray(wavs[0], dtype=np.float32), samplerate=sr, format="WAV")
    synth_ms = round((time.perf_counter() - t0) * 1000.0, 1)

    en_clone_sim = _cos_sim(extract_embedding(model, out_en), master)
    min_owner = min(heldout_scores)
    avg_owner = float(np.mean(heldout_scores))
    rec_thresh = round(max(impostor_score + 0.08, min(min_owner - 0.03, (min_owner + impostor_score) * 0.5)), 3)

    report = {
        "train_segments": len(train_vecs),
        "heldout_segments": len(heldout_segs),
        "heldout_owner_min_sim": round(min_owner, 4),
        "heldout_owner_avg_sim": round(avg_owner, 4),
        "impostor_kokoro_sim": round(impostor_score, 4),
        "recommended_neural_threshold": rec_thresh,
        "en_clone_to_ahmad_sim": round(en_clone_sim, 4),
        "en_clone_synth_ms": synth_ms,
        "verified_en_wav": str(out_en),
    }
    CALIBRATION_REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("[Calibrate] REPORT:\n" + json.dumps(report, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
