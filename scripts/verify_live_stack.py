"""End-to-End Live Stack Integration Verification for ORYON."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent


def wait_for_health(urls: list[str], timeout_s: float = 180.0) -> None:
    t0 = time.perf_counter()
    pending = set(urls)
    while pending and (time.perf_counter() - t0) < timeout_s:
        for u in list(pending):
            try:
                r = httpx.get(u, timeout=2.5)
                if r.status_code == 200:
                    print(f"[UP] {u} -> {r.text[:140]}")
                    pending.discard(u)
            except Exception:
                pass
        if pending:
            time.sleep(2.5)
    if pending:
        raise RuntimeError(f"Services did not become healthy in {timeout_s}s: {sorted(pending)}")


def main() -> int:
    wait_for_health(
        [
            "http://127.0.0.1:8765/health",
            "http://127.0.0.1:8771/health",
            "http://127.0.0.1:8772/health",
            "http://127.0.0.1:8773/health",
            "http://127.0.0.1:5173/",
        ],
        timeout_s=180.0,
    )

    print("\n--- 1. TTS Workers Live HTTP Synthesis ---")
    r_ml_tts = httpx.post(
        "http://127.0.0.1:8771/tts",
        json={
            "text": "നമസ്കാരം, ഞാൻ ഓറിയോൺ ആണ്.",
            "ref_audio_path": str(ROOT_DIR / "data" / "tts_ab_samples" / "smoke_kokoro.wav"),
            "ref_text": "Hello Oryon, all local systems and spatial telemetry are online.",
        },
        timeout=60.0,
    )
    r_ml_tts.raise_for_status()
    print(f"TTS IndicF5 ML: {len(r_ml_tts.content)} bytes | headers={ {k: v for k, v in r_ml_tts.headers.items() if k.lower().startswith('x-')} }")

    r_en_qwen = httpx.post(
        "http://127.0.0.1:8772/tts",
        json={
            "text": "All local telemetry and spatial controls are active.",
            "engine": "qwen3",
            "ref_audio_path": str(ROOT_DIR / "data" / "tts_ab_samples" / "smoke_kokoro.wav"),
            "ref_text": "Hello Oryon, all local systems and spatial telemetry are online.",
        },
        timeout=60.0,
    )
    r_en_qwen.raise_for_status()
    print(f"TTS Qwen3 EN:   {len(r_en_qwen.content)} bytes | headers={ {k: v for k, v in r_en_qwen.headers.items() if k.lower().startswith('x-')} }")

    r_en_kok = httpx.post(
        "http://127.0.0.1:8772/tts",
        json={"text": "All local telemetry and spatial controls are active.", "engine": "kokoro"},
        timeout=60.0,
    )
    r_en_kok.raise_for_status()
    print(f"TTS Kokoro EN:  {len(r_en_kok.content)} bytes | headers={ {k: v for k, v in r_en_kok.headers.items() if k.lower().startswith('x-')} }")

    print("\n--- 2. STT Worker Live Transcribe Checks ---")
    with open("data/tts_ab_samples/smoke_kokoro.wav", "rb") as f:
        r_en = httpx.post(
            "http://127.0.0.1:8773/transcribe",
            files={"audio": ("smoke_kokoro.wav", f, "audio/wav")},
            data={"language": "en"},
            timeout=60.0,
        )
    r_en.raise_for_status()
    print("STT EN:", r_en.json())

    with open("data/tts_ab_samples/smoke_ml_indicf5.wav", "rb") as f:
        r_ml = httpx.post(
            "http://127.0.0.1:8773/transcribe",
            files={"audio": ("smoke_ml_indicf5.wav", f, "audio/wav")},
            data={"language": "ml"},
            timeout=60.0,
        )
    r_ml.raise_for_status()
    print("STT ML:", r_ml.json())

    print("\n--- 3. Live Core Chat + Tool Calling + Math + HUD + Malayalam ---")
    prompts = [
        ("Telemetry/Battery/Time", "Check my system battery percentage and local time using system_info.", "en"),
        ("HUD Earth ML", "ഓറിയോൺ, ഭൂമി കാണിക്കൂ", "ml"),
        ("HUD Saturn EN", "Oryon, show Saturn on the HUD.", "en"),
        ("Math Solve", "Solve x^2 - 5x + 6 = 0", "en"),
        ("Math Plot Vectors", "Plot the vectors (1, 2, 3) and (4, 0, -1)", "en"),
        ("Math Calculus", "Differentiate and integrate x^3 + 2x using math_calculus.", "en"),
        ("Malayalam Q&A", "നിന്റെ പേര് എന്താണ്? മലയാളത്തിൽ പറയൂ.", "ml"),
    ]
    for label, prompt, lang in prompts:
        t0 = time.perf_counter()
        r = httpx.post(
            "http://127.0.0.1:8765/api/chat",
            json={"text": prompt, "language": lang, "speak": False},
            timeout=120.0,
        )
        r.raise_for_status()
        d = r.json()
        print(f"[{label}] wall={(time.perf_counter()-t0)*1000:.0f}ms | timings={d.get('timings')} | reply={d.get('text')!r}")

    print("\n--- 4. Harness Draft Memory Live Comparison (gemma4:e4b vs gemma4:e2b) ---")
    cmp_r = httpx.post(
        "http://127.0.0.1:8765/api/harness/compare",
        json={"prompt": "Summarize ORYON in one short spoken sentence.", "models": ["gemma4:e4b", "gemma4:e2b"]},
        timeout=180.0,
    )
    cmp_r.raise_for_status()
    print("Harness Compare:", json.dumps(cmp_r.json(), indent=2, ensure_ascii=False))

    print("\n--- 5. Simultaneous GPU VRAM & Ollama Status ---")
    ps = subprocess.run(["ollama", "ps"], capture_output=True, text=True, timeout=5)
    nv = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu,temperature.gpu", "--format=csv"],
        capture_output=True,
        text=True,
        timeout=5,
    )
    print("ollama ps:\n" + (ps.stdout or ps.stderr))
    print("nvidia-smi:\n" + (nv.stdout or nv.stderr))

    print("\nPASS: Live end-to-end stack verification succeeded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
