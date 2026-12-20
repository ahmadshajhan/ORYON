"""Segment, clean, transcribe, and prepare owner voice cloning datasets from an uploaded audio file."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import soundfile as sf

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.config import load_config  # noqa: E402


VOICES_DIR = ROOT_DIR / "data" / "voices"
DATASET_DIR = VOICES_DIR / "ahmad_dataset"


def _ffmpeg_to_wav(src: Path, dst: Path, sr: int = 24000, filters: str | None = None) -> None:
    cmd = ["ffmpeg", "-y", "-i", str(src), "-ac", "1", "-ar", str(sr)]
    if filters:
        cmd.extend(["-af", filters])
    cmd.extend(["-c:a", "pcm_s16le", str(dst)])
    subprocess.run(cmd, check=True, capture_output=True)


def _trim_silence_and_norm(wav: np.ndarray, sr: int, top_db: float = 30.0) -> np.ndarray:
    mono = wav.mean(axis=1) if wav.ndim > 1 else wav.copy()
    mono = mono.astype(np.float32)
    peak = float(np.max(np.abs(mono))) if len(mono) else 0.0
    if peak < 1e-5:
        return mono
    thresh = peak * (10 ** (-top_db / 20.0))
    idx = np.where(np.abs(mono) > thresh)[0]
    if len(idx) > 0:
        pad = int(0.12 * sr)
        mono = mono[max(0, int(idx[0]) - pad) : min(len(mono), int(idx[-1]) + pad)]
    rms = float(np.sqrt(np.mean(mono**2))) if len(mono) else 0.0
    if rms > 1e-6:
        gain = min(12.0, 0.14 / rms)
        mono = np.clip(mono * gain, -0.95, 0.95)
    return mono


def extract_clean_segments(src_audio: Path, max_segments: int = 60) -> list[dict[str, Any]]:
    """Use Silero VAD + RMS quality filters to extract crisp 2.5s-11s speech chunks at 24 kHz."""
    from silero_vad import get_speech_timestamps, load_silero_vad
    import torch

    DATASET_DIR.mkdir(parents=True, exist_ok=True)
    seg_dir = DATASET_DIR / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        wav_16k = tmp / "full_16k.wav"
        wav_24k = tmp / "full_24k.wav"
        # Mild highpass + broadcast loudnorm removes room rumble without coloring timbre
        _ffmpeg_to_wav(src_audio, wav_16k, sr=16000, filters="highpass=f=75")
        _ffmpeg_to_wav(src_audio, wav_24k, sr=24000, filters="highpass=f=75")

        audio_16k, _ = sf.read(str(wav_16k), dtype="float32")
        audio_24k, _ = sf.read(str(wav_24k), dtype="float32")

        vad_model = load_silero_vad()
        timestamps = get_speech_timestamps(
            torch.from_numpy(audio_16k),
            vad_model,
            sampling_rate=16000,
            min_speech_duration_ms=1500,
            max_speech_duration_s=10.5,
            min_silence_duration_ms=420,
            speech_pad_ms=140,
        )

    # Merge tiny consecutive English/Malayalam phrases if combined <= 9.5s when right next to each other
    merged: list[dict[str, int]] = []
    for ts in timestamps:
        s, e = int(ts["start"]), int(ts["end"])
        if merged and (s - merged[-1]["end"]) < 8000 and (e - merged[-1]["start"]) <= 9.5 * 16000:
            merged[-1]["end"] = e
        else:
            merged.append({"start": s, "end": e})

    records: list[dict[str, Any]] = []
    for idx, ts in enumerate(merged):
        s16, e16 = ts["start"], ts["end"]
        dur = (e16 - s16) / 16000.0
        if dur < 2.2 or dur > 11.5:
            continue
        s24 = int((s16 / 16000.0) * 24000)
        e24 = min(len(audio_24k), int((e16 / 16000.0) * 24000))
        clip = _trim_silence_and_norm(audio_24k[s24:e24], sr=24000)
        if len(clip) < int(2.2 * 24000):
            continue

        rms = float(np.sqrt(np.mean(clip**2)))
        peak = float(np.max(np.abs(clip)))
        crest = peak / max(rms, 1e-6)
        # Skip heavy mouse-click bursts or ultra-quiet clips
        if rms < 0.04 or crest > 12.0:
            continue

        clip_path = seg_dir / f"ahmad_{idx:03d}.wav"
        sf.write(str(clip_path), clip, samplerate=24000, subtype="PCM_16")
        records.append(
            {
                "id": f"ahmad_{idx:03d}",
                "audio": str(clip_path),
                "start_sec": round(s16 / 16000.0, 2),
                "end_sec": round(e16 / 16000.0, 2),
                "duration_sec": round(len(clip) / 24000.0, 2),
                "rms": round(rms, 4),
                "crest": round(crest, 2),
            }
        )
        if len(records) >= max_segments:
            break

    return records


def transcribe_segments_via_stt(records: list[dict[str, Any]], stt_url: str = "http://127.0.0.1:8773/transcribe") -> list[dict[str, Any]]:
    """Transcribe segments cleanly via local STT worker (small.en + IndicConformer)."""
    for i, rec in enumerate(records):
        wav_path = Path(rec["audio"])
        # Probe start_sec < 6.0 with English, and remaining segments with IndicConformer Malayalam
        lang_hint = "en" if float(rec.get("start_sec", 99.0)) < 6.0 else "ml"
        with wav_path.open("rb") as f:
            r = httpx.post(
                stt_url,
                files={"audio": (wav_path.name, f, "audio/wav")},
                data={"language": lang_hint},
                timeout=90.0,
            )
        if r.status_code == 200:
            res = r.json()
            rec["text"] = unicodedata.normalize("NFC", str(res.get("text", "")).strip())
            rec["language"] = res.get("language", lang_hint)
        else:
            rec["text"] = ""
            rec["language"] = "unknown"
        if (i + 1) % 10 == 0 or i == 0:
            print(f"[STT] {i + 1}/{len(records)} ({rec['id']} [{rec['language']}]) -> {rec['text'][:80]}", flush=True)
    return records


def select_best_references(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Select studio-best EN and ML references from transcribed clips and write user_en/user_ml files."""
    VOICES_DIR.mkdir(parents=True, exist_ok=True)
    import shutil

    en_cands = [r for r in records if r.get("language") == "en" and len(r.get("text", "")) > 12]
    ml_cands = [
        r
        for r in records
        if r.get("language") == "ml"
        and len(r.get("text", "")) >= 18
        and 3.8 <= float(r.get("duration_sec", 0)) <= 10.0
    ]

    def _ml_score(rec: dict[str, Any]) -> float:
        txt = rec.get("text", "")
        ml_chars = sum(1 for c in txt if 0x0D00 <= ord(c) <= 0x0D7F)
        ratio = ml_chars / max(1, len(txt.replace(" ", "")))
        dur = float(rec.get("duration_sec", 0))
        # Prefer pure Malayalam ~6-9s cleanly articulated
        dur_bonus = 1.0 - abs(dur - 7.0) / 10.0
        return ratio * 2.0 + dur_bonus + min(0.5, ml_chars / 120.0)

    out: dict[str, Any] = {}
    if en_cands:
        best_en = sorted(en_cands, key=lambda r: float(r.get("rms", 0)), reverse=True)[0]
        en_wav = VOICES_DIR / "user_en.wav"
        en_txt = VOICES_DIR / "user_en.txt"
        shutil.copy2(best_en["audio"], en_wav)
        en_txt.write_text(best_en["text"], encoding="utf-8")
        out["user_en"] = {"wav": str(en_wav), "text": best_en["text"], "dur": best_en["duration_sec"]}

    if ml_cands:
        best_ml = sorted(ml_cands, key=_ml_score, reverse=True)[0]
        ml_wav = VOICES_DIR / "user_ml.wav"
        ml_txt = VOICES_DIR / "user_ml.txt"
        shutil.copy2(best_ml["audio"], ml_wav)
        ml_txt.write_text(best_ml["text"], encoding="utf-8")
        out["user_ml"] = {"wav": str(ml_wav), "text": best_ml["text"], "dur": best_ml["duration_sec"], "id": best_ml["id"]}
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio-file", type=Path, default=ROOT_DIR / "refrence.adding")
    parser.add_argument("--max-segments", type=int, default=60)
    parser.add_argument("--max-transcribe", type=int, default=20)
    parser.add_argument("--transcribe", action="store_true")
    parser.add_argument("--transcribe-only", action="store_true")
    args = parser.parse_args()

    manifest = DATASET_DIR / "manifest.jsonl"
    if args.transcribe_only and manifest.exists():
        records = [json.loads(line) for line in manifest.read_text(encoding="utf-8").splitlines() if line.strip()]
    else:
        if not args.audio_file.exists():
            print(f"ERROR: Source audio file not found: {args.audio_file}")
            return 1
        print(f"[Segmenter] Extracting clean segments from {args.audio_file}...")
        records = extract_clean_segments(args.audio_file, max_segments=args.max_segments)
        print(f"[Segmenter] Extracted {len(records)} clean 24 kHz clips to {DATASET_DIR / 'segments'}")

    if args.transcribe or args.transcribe_only:
        cfg = load_config().get("network", {})
        url = f"http://{cfg.get('host', '127.0.0.1')}:{int(cfg.get('stt_port', 8773))}/transcribe"
        subset = records[: max(1, args.max_transcribe)]
        transcribe_segments_via_stt(subset, stt_url=url)
        selected = select_best_references(subset)
        print(f"[References] Selected best clips: {json.dumps(selected, ensure_ascii=False)}")

    manifest.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n", encoding="utf-8")
    print(f"[Segmenter] Wrote manifest: {manifest}")

    # Enroll acoustic speaker voiceprint across all clean owner clips
    from audio.speaker_verify import enroll_acoustic_voiceprint

    vp = enroll_acoustic_voiceprint([Path(r["audio"]) for r in records])
    print(f"[Voiceprint] Enrolled acoustic print: {vp}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
