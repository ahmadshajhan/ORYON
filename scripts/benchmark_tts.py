"""TTS A/B Benchmark Script: measures RTF and first-chunk latency for IndicF5 & Qwen3-TTS / Kokoro."""

from __future__ import annotations

import time
from pathlib import Path

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT_DIR / "data" / "tts_ab_samples"


def bench_one(label: str, url: str, payload: dict, out_name: str) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    try:
        r = httpx.post(url, json=payload, timeout=60.0)
        r.raise_for_status()
        ms = (time.perf_counter() - t0) * 1000.0
        out_path = OUT_DIR / out_name
        out_path.write_bytes(r.content)
        print(
            f"[PASS] {label:<24} | wall={ms:.1f}ms | cache={r.headers.get('X-Cache')} "
            f"| rtf={r.headers.get('X-RTF', 'n/a')} | saved={out_path}"
        )
    except Exception as exc:
        print(f"[FAIL] {label:<24} | {exc}")


if __name__ == "__main__":
    bench_one(
        "IndicF5 Malayalam",
        "http://127.0.0.1:8771/tts",
        {"text": "നമസ്കാരം, ഞാൻ ഓറിയോൺ ആണ്. എല്ലാ സിസ്റ്റങ്ങളും സജ്ജമാണ്."},
        "ab_ml_indicf5.wav",
    )
    bench_one(
        "Qwen3-TTS English",
        "http://127.0.0.1:8772/tts",
        {"text": "Hello, I am Oryon. All local systems and telemetry are online.", "engine": "qwen3"},
        "ab_en_qwen3.wav",
    )
    bench_one(
        "Kokoro English",
        "http://127.0.0.1:8772/tts",
        {"text": "Hello, I am Oryon. All local systems and telemetry are online.", "engine": "kokoro"},
        "ab_en_kokoro.wav",
    )
