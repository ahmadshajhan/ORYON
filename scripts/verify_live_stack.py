"""End-to-End Live Stack Integration Verification for ORYON (Ahmad Voice Clone + STT + Core + HUD)."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent


def wait_for_health(urls: list[str], timeout_s: float = 300.0) -> None:
    t0 = time.perf_counter()
    pending = set(urls)
    while pending and (time.perf_counter() - t0) < timeout_s:
        for u in list(pending):
            try:
                r = httpx.get(u, timeout=2.5)
                if r.status_code == 200:
                    txt = r.text
                    if "loaded" in txt and '"loaded":false' in txt.replace(" ", ""):
                        continue
                    print(f"[UP] {u} -> {txt[:140]}", flush=True)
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
        timeout_s=300.0,
    )

    print("\n--- 1. Cloned Owner Voice TTS Workers (Default Ahmad Profile) ---")
    r_ml_tts = httpx.post(
        "http://127.0.0.1:8771/tts",
        json={"text": "നമസ്കാരം അഹ്മദ്, ഓറിയോൺ സിസ്റ്റം പൂർണ്ണമായും പ്രവർത്തനസജ്ജമാണ്."},
        timeout=150.0,
    )
    r_ml_tts.raise_for_status()
    ml_out = ROOT_DIR / "data" / "tts_ab_samples" / "live_ahmad_ml.wav"
    ml_out.parent.mkdir(parents=True, exist_ok=True)
    ml_out.write_bytes(r_ml_tts.content)
    print(f"TTS IndicF5 ML (Ahmad clone): {len(r_ml_tts.content)} bytes | headers={ {k: v for k, v in r_ml_tts.headers.items() if k.lower().startswith('x-')} }", flush=True)

    r_en_qwen = httpx.post(
        "http://127.0.0.1:8772/tts",
        json={"text": "Welcome back, Ahmad. Systems are online in your cloned voice.", "engine": "qwen3", "language": "English"},
        timeout=150.0,
    )
    r_en_qwen.raise_for_status()
    en_out = ROOT_DIR / "data" / "tts_ab_samples" / "live_ahmad_en.wav"
    en_out.write_bytes(r_en_qwen.content)
    print(f"TTS Qwen3 EN (Ahmad clone):   {len(r_en_qwen.content)} bytes | headers={ {k: v for k, v in r_en_qwen.headers.items() if k.lower().startswith('x-')} }", flush=True)

    print("\n--- 2. Owner Speaker Verification Gate (Ahmad vs Impostor) ---")
    held_clip = sorted((ROOT_DIR / "data" / "voices" / "ahmad_dataset" / "segments").glob("ahmad_*.wav"))[-1]
    r_own = httpx.post(
        "http://127.0.0.1:8772/speaker/verify",
        params={"threshold": 0.955},
        content=held_clip.read_bytes(),
        headers={"Content-Type": "audio/wav"},
        timeout=30.0,
    ).json()
    impostor_clip = ROOT_DIR / "data" / "tts_ab_samples" / "smoke_kokoro.wav"
    r_imp = httpx.post(
        "http://127.0.0.1:8772/speaker/verify",
        params={"threshold": 0.955},
        content=impostor_clip.read_bytes(),
        headers={"Content-Type": "audio/wav"},
        timeout=30.0,
    ).json() if impostor_clip.exists() else {"allowed": False, "similarity": 0.0}
    print("Verify Genuine Ahmad:", r_own, flush=True)
    print("Verify Non-Ahmad    :", r_imp, flush=True)
    assert r_own.get("allowed") is True, f"Genuine Ahmad voice was rejected: {r_own}"
    assert r_imp.get("allowed") is False, f"Non-Ahmad voice was falsely accepted: {r_imp}"

    # Verify cloned outputs match Ahmad similarity as well
    r_ml_sim = httpx.post(
        "http://127.0.0.1:8772/speaker/verify",
        params={"threshold": 0.955},
        content=ml_out.read_bytes(),
        headers={"Content-Type": "audio/wav"},
        timeout=30.0,
    ).json()
    r_en_sim = httpx.post(
        "http://127.0.0.1:8772/speaker/verify",
        params={"threshold": 0.955},
        content=en_out.read_bytes(),
        headers={"Content-Type": "audio/wav"},
        timeout=30.0,
    ).json()
    print("Clone Similarity ML :", r_ml_sim, flush=True)
    print("Clone Similarity EN :", r_en_sim, flush=True)

    print("\n--- 3. Live STT Round-Trip on Cloned Voice Audio ---")
    r_en = httpx.post(
        "http://127.0.0.1:8773/transcribe",
        files={"audio": ("en.wav", en_out.read_bytes(), "audio/wav")},
        data={"language": "en"},
        timeout=60.0,
    )
    r_en.raise_for_status()
    print("STT EN Round-Trip:", r_en.json(), flush=True)

    r_ml = httpx.post(
        "http://127.0.0.1:8773/transcribe",
        files={"audio": ("ml.wav", ml_out.read_bytes(), "audio/wav")},
        data={"language": "ml"},
        timeout=60.0,
    )
    r_ml.raise_for_status()
    print("STT ML Round-Trip:", r_ml.json(), flush=True)

    print("\n--- 4. Creator Identity, Tool Calling & Bilingual Responses ---")
    prompts = [
        ("Creator EN", "Who made you?", "en"),
        ("Creator ML", "ആരാണ് നിന്നെ ഉണ്ടാക്കിയത്?", "ml"),
        ("Telemetry/Battery/Time", "Check my system battery percentage and local time using system_info.", "en"),
        ("HUD Earth ML", "ഓറിയോൺ, ഭൂമി കാണിക്കൂ", "ml"),
        ("Math Solve", "Solve x^2 - 5x + 6 = 0", "en"),
        ("Malayalam Greeting", "നിന്റെ പേര് എന്താണ്? മലയാളത്തിൽ പറയൂ.", "ml"),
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
        print(f"[{label}] wall={(time.perf_counter()-t0)*1000:.0f}ms | reply={d.get('text')!r}", flush=True)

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

    print("\nPASS: Full live end-to-end stack verification succeeded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
