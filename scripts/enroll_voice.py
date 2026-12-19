"""Interactive voice enrollment script: records 24 kHz mono normalized reference clips for IndicF5 & Qwen3-TTS."""

from __future__ import annotations

import argparse
import sys
import unicodedata
from pathlib import Path

import numpy as np
import sounddevice as sd
import soundfile as sf

ROOT_DIR = Path(__file__).resolve().parent.parent
VOICES_DIR = ROOT_DIR / "data" / "voices"

PROMPTS = {
    "ml": {
        "prompt": "നമസ്കാരം, ഞാൻ ഓറിയോൺ അസിസ്റ്റന്റിനായി എന്റെ ശബ്ദം രജിസ്റ്റർ ചെയ്യുകയാണ്. ഇന്ന് കാലാവസ്ഥ വളരെ സുഖകരമാണ്.",
        "wav": "user_ml.wav",
        "txt": "user_ml.txt",
    },
    "en": {
        "prompt": "Hello Oryon, I am enrolling my personal voice profile today so every alert and reply sounds naturally like me.",
        "wav": "user_en.wav",
        "txt": "user_en.txt",
    },
}


def trim_and_normalize(audio: np.ndarray, sr: int = 24000, top_db: float = 28.0) -> np.ndarray:
    mono = audio.mean(axis=1) if audio.ndim > 1 else audio.copy()
    mono = mono.astype(np.float32)
    peak = float(np.max(np.abs(mono))) if len(mono) else 0.0
    if peak < 1e-5:
        return mono
    thresh = peak * (10 ** (-top_db / 20.0))
    idx = np.where(np.abs(mono) > thresh)[0]
    if len(idx) > 0:
        pad = int(0.15 * sr)
        start = max(0, int(idx[0]) - pad)
        end = min(len(mono), int(idx[-1]) + pad)
        mono = mono[start:end]
    rms = float(np.sqrt(np.mean(mono**2))) if len(mono) else 0.0
    if rms > 1e-6:
        # Target ~ -18 dBFS loudness
        gain = min(10.0, 0.125 / rms)
        mono = np.clip(mono * gain, -0.95, 0.95)
    return mono


def enroll_one(lang: str, seconds: int) -> None:
    VOICES_DIR.mkdir(parents=True, exist_ok=True)
    spec = PROMPTS[lang]
    print(f"\n=== Enroll {lang.upper()} Reference Voice ({seconds}s @ 24 kHz) ===")
    print(f"Please read aloud:\n  {spec['prompt']}\n")
    input("Press ENTER to start recording...")
    print("Recording now...")
    rec = sd.rec(int(seconds * 24000), samplerate=24000, channels=1, dtype="float32")
    sd.wait()
    print("Recording finished. Trimming & normalizing...")
    clean = trim_and_normalize(rec, sr=24000)

    wav_path = VOICES_DIR / spec["wav"]
    txt_path = VOICES_DIR / spec["txt"]
    sf.write(str(wav_path), clean, samplerate=24000, subtype="PCM_16")

    user_txt = input(f"Confirm transcript (ENTER to accept default):\n[{spec['prompt']}]\n> ").strip()
    final_txt = unicodedata.normalize("NFC", user_txt or spec["prompt"])
    txt_path.write_text(final_txt, encoding="utf-8")
    print(f"Saved {wav_path} ({len(clean)/24000:.2f}s) and {txt_path}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lang", choices=["ml", "en", "both"], default="both")
    parser.add_argument("--seconds", type=int, default=8)
    args = parser.parse_args()
    langs = ["ml", "en"] if args.lang == "both" else [args.lang]
    for lang in langs:
        enroll_one(lang, args.seconds)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
