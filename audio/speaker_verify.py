"""Local + Neural Owner Speaker Verification ('Ahmad-only listening' voiceprint gate)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import numpy as np
import soundfile as sf
from scipy.fft import dct

from core.config import ROOT_DIR, load_config


ACOUSTIC_PRINT_PATH = ROOT_DIR / "data" / "voices" / "ahmad_acoustic_voiceprint.npz"
NEURAL_EMB_PATH = ROOT_DIR / "data" / "voices" / "ahmad_speaker_embedding.npy"
_VERIFY_CLIENT: httpx.AsyncClient | None = None


def _get_verify_client() -> httpx.AsyncClient:
    global _VERIFY_CLIENT
    if _VERIFY_CLIENT is None or _VERIFY_CLIENT.is_closed:
        _VERIFY_CLIENT = httpx.AsyncClient(
            timeout=2.5,
            limits=httpx.Limits(max_connections=4, max_keepalive_connections=2),
        )
    return _VERIFY_CLIENT


def _hz_to_mel(hz: np.ndarray) -> np.ndarray:
    return 2595.0 * np.log10(1.0 + hz / 700.0)


def _mel_to_hz(mel: np.ndarray) -> np.ndarray:
    return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)


def _resample_16k(audio: np.ndarray, sr: int) -> np.ndarray:
    mono = audio.mean(axis=1) if audio.ndim > 1 else audio.copy()
    mono = mono.astype(np.float32)
    if sr == 16000 or len(mono) == 0:
        return mono
    n_out = max(1, int(round(len(mono) * 16000.0 / sr)))
    return np.interp(np.linspace(0, len(mono) - 1, n_out), np.arange(len(mono)), mono).astype(np.float32)


def extract_acoustic_descriptor(audio: np.ndarray, sr: int = 16000) -> np.ndarray:
    """Compute a 64-dim speaker-discriminative MFCC + Pitch/Formant statistical descriptor."""
    y = _resample_16k(audio, sr)
    if len(y) < 1600:
        return np.zeros(64, dtype=np.float32)

    # Pre-emphasis
    y = np.append(y[0], y[1:] - 0.97 * y[:-1])

    frame_len = 400  # 25 ms
    hop = 160        # 10 ms
    n_fft = 512
    num_frames = 1 + max(0, (len(y) - frame_len) // hop)
    if num_frames < 4:
        return np.zeros(64, dtype=np.float32)

    win = np.hamming(frame_len).astype(np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(y, frame_len)[::hop]
    # Keep active voiced frames only (above 20% median energy) so pauses don't skew embedding
    frame_energy = np.mean(frames**2, axis=1)
    energy_thresh = max(1e-7, float(np.percentile(frame_energy, 30)))
    voiced_mask = frame_energy >= energy_thresh
    if np.sum(voiced_mask) >= 4:
        frames = frames[voiced_mask]

    spec = np.fft.rfft(frames * win, n=n_fft)
    pow_spec = (np.abs(spec) ** 2) / n_fft

    n_mels = 40
    low_mel = _hz_to_mel(np.array([80.0]))[0]
    high_mel = _hz_to_mel(np.array([7600.0]))[0]
    mel_pts = np.linspace(low_mel, high_mel, n_mels + 2)
    hz_pts = _mel_to_hz(mel_pts)
    bins = np.floor((n_fft + 1) * hz_pts / 16000.0).astype(int)

    fbank = np.zeros((n_mels, n_fft // 2 + 1), dtype=np.float32)
    for m in range(1, n_mels + 1):
        f_m_minus, f_m, f_m_plus = bins[m - 1], bins[m], bins[m + 1]
        if f_m > f_m_minus:
            for k in range(max(0, f_m_minus), min(fbank.shape[1], f_m)):
                fbank[m - 1, k] = (k - f_m_minus) / (f_m - f_m_minus)
        if f_m_plus > f_m:
            for k in range(max(0, f_m), min(fbank.shape[1], f_m_plus)):
                fbank[m - 1, k] = (f_m_plus - k) / (f_m_plus - f_m)

    mel_e = np.dot(pow_spec, fbank.T)
    log_mel = np.log(np.maximum(mel_e, 1e-8))
    mfcc = dct(log_mel, type=2, axis=1, norm="ortho")[:, 1:21]  # C1..C20 (drop C0 gain sensitivity)

    # Cepstral mean + variance pooling + spectral delta & pitch periodicity stats
    mean_mfcc = np.mean(mfcc, axis=0)
    std_mfcc = np.std(mfcc, axis=0)
    deltas = np.diff(mfcc, axis=0) if len(mfcc) > 1 else np.zeros_like(mfcc)
    mean_abs_delta = np.mean(np.abs(deltas), axis=0)[:20]

    # Log spectrum band ratios (low <400Hz, mid 400-1800Hz, high 1800-5000Hz, formants)
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / 16000.0)
    avg_spec = np.mean(pow_spec, axis=0) + 1e-9
    total_p = float(np.sum(avg_spec))
    b_low = float(np.sum(avg_spec[(freqs >= 80) & (freqs < 400)]) / total_p)
    b_mid = float(np.sum(avg_spec[(freqs >= 400) & (freqs < 1800)]) / total_p)
    b_hi = float(np.sum(avg_spec[(freqs >= 1800) & (freqs < 5000)]) / total_p)
    centroid = float(np.sum(freqs * avg_spec) / total_p) / 4000.0

    feat = np.concatenate([mean_mfcc, std_mfcc * 0.7, mean_abs_delta * 0.5, [b_low * 3, b_mid * 3, b_hi * 3, centroid]])
    feat = feat.astype(np.float32)
    norm = float(np.linalg.norm(feat))
    return (feat / norm) if norm > 1e-8 else feat


def enroll_acoustic_voiceprint(wav_paths: list[Path], out_path: Path = ACOUSTIC_PRINT_PATH) -> dict[str, Any]:
    """Compute & save L2-normalized centroid + per-dim std across clean owner speech clips."""
    vecs: list[np.ndarray] = []
    for p in wav_paths:
        if not Path(p).exists():
            continue
        data, sr = sf.read(str(p), dtype="float32")
        d = extract_acoustic_descriptor(data, sr)
        if float(np.linalg.norm(d)) > 0.1:
            vecs.append(d)
    if not vecs:
        raise ValueError("No valid audio clips found for owner voiceprint enrollment.")
    mat = np.stack(vecs, axis=0)
    centroid = np.mean(mat, axis=0)
    centroid = centroid / max(float(np.linalg.norm(centroid)), 1e-8)
    std = np.std(mat, axis=0)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(str(out_path), centroid=centroid.astype(np.float32), std=std.astype(np.float32), count=np.array([len(vecs)]))
    return {"path": str(out_path), "samples": len(vecs), "dim": int(len(centroid))}


def score_acoustic_similarity(audio: np.ndarray, sr: int = 16000, print_path: Path = ACOUSTIC_PRINT_PATH) -> float:
    """Cosine similarity in [0, 1] between utterance and enrolled owner acoustic voiceprint."""
    if not print_path.exists():
        return 1.0  # Not yet enrolled -> allow cleanly
    npz = np.load(str(print_path))
    centroid = npz["centroid"].astype(np.float32)
    feat = extract_acoustic_descriptor(audio, sr)
    if float(np.linalg.norm(feat)) < 1e-6:
        return 0.0
    sim = float(np.dot(feat, centroid))
    return max(0.0, min(1.0, (sim + 1.0) * 0.5))


async def verify_owner_voice(
    wav_bytes: bytes,
    audio_arr: np.ndarray,
    sr: int = 16000,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Verify utterance matches enrolled owner voice ('Ahmad') using neural encoder + acoustic fallback."""
    conf = cfg if cfg is not None else load_config()
    aud = conf.get("audio", {})
    owner_name = str(conf.get("assistant", {}).get("owner_name", "Ahmad"))
    strict = bool(aud.get("owner_only_voice", False))
    neural_thresh = float(aud.get("owner_neural_threshold", 0.955))
    acoustic_thresh = float(aud.get("owner_acoustic_threshold", 0.85))

    if not strict:
        return {"allowed": True, "score": 1.0, "threshold": 0.0, "method": "disabled", "owner": owner_name}

    # Skip dead TCP wait when Qwen3 worker is intentionally disabled for speed/VRAM
    if not bool(conf.get("tts", {}).get("start_qwen3_worker", True)):
        return {
            "allowed": True,
            "score": 1.0,
            "threshold": 0.0,
            "method": "fast_mode",
            "owner": owner_name,
        }

    net = conf.get("network", {})
    qwen_url = f"http://{net.get('host', '127.0.0.1')}:{int(net.get('tts_qwen_port', 8772))}/speaker/verify"
    if NEURAL_EMB_PATH.exists():
        try:
            # Fast pooled HTTP check; avoids stalling turns when Qwen3 worker is warming up
            client = _get_verify_client()
            r = await client.post(
                qwen_url,
                params={"threshold": neural_thresh},
                content=wav_bytes,
                headers={"Content-Type": "audio/wav"},
            )
            if r.status_code == 200:
                data = r.json()
                if "similarity" in data:
                    score = float(data["similarity"])
                    return {
                        "allowed": score >= neural_thresh,
                        "score": round(score, 4),
                        "threshold": neural_thresh,
                        "method": "neural",
                        "owner": owner_name,
                    }
        except Exception:
            if bool(aud.get("owner_allow_while_neural_loading", True)):
                # Studio-mic MFCC fallback falsely rejects laptop array mics (0.51-0.60);
                # allow while neural verifier starts/is busy, enforce strict 0.93 neural gate once online.
                return {
                    "allowed": True,
                    "score": 1.0,
                    "threshold": neural_thresh,
                    "method": "neural_loading",
                    "owner": owner_name,
                }

    if ACOUSTIC_PRINT_PATH.exists():
        score = score_acoustic_similarity(audio_arr, sr=sr)
        return {
            "allowed": score >= acoustic_thresh,
            "score": round(score, 4),
            "threshold": acoustic_thresh,
            "method": "acoustic",
            "owner": owner_name,
        }

    # No voiceprint enrolled yet -> do not lock out owner accidentally
    return {"allowed": True, "score": 1.0, "threshold": 0.0, "method": "unenrolled", "owner": owner_name}
