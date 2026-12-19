"""Wake-word collection & false-accept / false-reject evaluation script for 'Oryon'."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import sounddevice as sd
import soundfile as sf

ROOT_DIR = Path(__file__).resolve().parent.parent
WW_DIR = ROOT_DIR / "data" / "wakeword_samples"


def record_samples(kind: str, count: int = 30, seconds: float = 2.0) -> None:
    out_dir = WW_DIR / kind
    out_dir.mkdir(parents=True, exist_ok=True)
    prompt = "Say 'Oryon'" if kind == "positive" else "Speak normal background speech WITHOUT saying Oryon"
    print(f"\n=== Recording {count} {kind} wake-word samples ({seconds}s each @ 16 kHz) ===")
    for i in range(1, count + 1):
        input(f"[{i}/{count}] Press ENTER and {prompt}...")
        rec = sd.rec(int(seconds * 16000), samplerate=16000, channels=1, dtype="float32")
        sd.wait()
        path = out_dir / f"{kind}_{i:02d}.wav"
        sf.write(str(path), rec[:, 0], samplerate=16000, subtype="PCM_16")
        print(f"  Saved {path.name}")


def evaluate_samples(model_path: Path, threshold: float = 0.55) -> None:
    from openwakeword.model import Model

    if not model_path.exists():
        print(f"Custom wakeword ONNX not found at {model_path}. Train with openWakeWord Colab or place oryon.onnx there.")
        return
    oww = Model(wakeword_models=[str(model_path)], inference_framework="onnx")

    for kind in ("positive", "negative"):
        folder = WW_DIR / kind
        wavs = sorted(folder.glob("*.wav")) if folder.exists() else []
        if not wavs:
            print(f"[SKIP] No {kind} samples in {folder}")
            continue
        hits = 0
        for w in wavs:
            oww.reset()
            audio, _ = sf.read(str(w), dtype="int16")
            triggered = False
            for i in range(0, len(audio) - 1280, 1280):
                preds = oww.predict(audio[i : i + 1280])
                if any(v >= threshold for v in preds.values()):
                    triggered = True
                    break
            if triggered:
                hits += 1
        total = len(wavs)
        if kind == "positive":
            print(f"Positive Recall: {hits}/{total} ({100*hits/total:.1f}%), False Rejects: {total-hits}")
        else:
            print(f"Negative False Accepts: {hits}/{total} ({100*hits/total:.1f}%)")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["record-pos", "record-neg", "eval"])
    p.add_argument("--count", type=int, default=30)
    p.add_argument("--model", default=str(ROOT_DIR / "models" / "wakeword" / "oryon.onnx"))
    args = p.parse_args()
    if args.mode == "record-pos":
        record_samples("positive", count=args.count)
    elif args.mode == "record-neg":
        record_samples("negative", count=args.count)
    else:
        evaluate_samples(Path(args.model))
