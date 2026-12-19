"""STT Benchmark Harness: evaluates Malayalam, English & mixed 20-utterance WER and latency."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import httpx
from jiwer import wer

ROOT_DIR = Path(__file__).resolve().parent.parent
TEST_MANIFEST = ROOT_DIR / "data" / "stt_test_set.json"

DEFAULT_UTT_PROMPTS = [
    {"id": "cmd_ml_1", "lang": "ml", "ref": "ഓറിയോൺ യൂട്യൂബ് തുറക്കൂ"},
    {"id": "cmd_ml_2", "lang": "ml", "ref": "ഓറിയോൺ വാട്സ്ആപ്പ് തുറക്കൂ"},
    {"id": "cmd_ml_3", "lang": "ml", "ref": "ഓറിയോൺ ഭൂമി കാണിക്കൂ"},
    {"id": "cmd_ml_4", "lang": "ml", "ref": "ഇപ്പോൾ സമയം എത്രയായി"},
    {"id": "cmd_ml_5", "lang": "ml", "ref": "ബാറ്ററി എത്ര ശതമാനം ഉണ്ട്"},
    {"id": "cmd_en_1", "lang": "en", "ref": "Oryon show Saturn"},
    {"id": "cmd_en_2", "lang": "en", "ref": "Oryon solve x squared minus 5x plus 6 equals zero"},
    {"id": "cmd_en_3", "lang": "en", "ref": "Oryon plot the vectors 1 2 3 and 4 0 minus 1"},
    {"id": "cmd_en_4", "lang": "en", "ref": "Oryon set a timer for five minutes"},
    {"id": "cmd_en_5", "lang": "en", "ref": "Oryon check weather in Kochi"},
    {"id": "sen_ml_1", "lang": "ml", "ref": "ഇന്ന് കൊച്ചിയിലെ കാലാവസ്ഥ എങ്ങനെയാണ്"},
    {"id": "sen_ml_2", "lang": "ml", "ref": "എനിക്ക് ഒരു പുതിയ റിമൈൻഡർ സെറ്റ് ചെയ്യണം"},
    {"id": "sen_ml_3", "lang": "ml", "ref": "അഞ്ച് മിനിറ്റ് കഴിഞ്ഞ് എന്നെ ഓർമ്മിപ്പിക്കൂ"},
    {"id": "sen_ml_4", "lang": "ml", "ref": "ഗണിതശാസ്ത്ര ലാബ് സ്ക്രീനിൽ കാണിക്കൂ"},
    {"id": "sen_ml_5", "lang": "ml", "ref": "വോളിയം അല്പം കുറയ്ക്കൂ"},
    {"id": "sen_en_1", "lang": "en", "ref": "Differentiate x cubed plus two x with respect to x"},
    {"id": "sen_en_2", "lang": "en", "ref": "Switch theme to Viridian emerald"},
    {"id": "sen_mix_1", "lang": "ml", "ref": "Oryon Chrome തുറന്ന് weather search ചെയ്യൂ"},
    {"id": "sen_mix_2", "lang": "ml", "ref": "ഇന്നത്തെ CPU GPU usage പറയൂ"},
    {"id": "sen_mix_3", "lang": "ml", "ref": "WhatsApp open ചെയ്ത് message അയക്കാൻ തയ്യാറാകൂ"},
]


def ensure_manifest() -> list[dict[str, str]]:
    if not TEST_MANIFEST.exists():
        TEST_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        TEST_MANIFEST.write_text(json.dumps(DEFAULT_UTT_PROMPTS, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Created 20-utterance STT test manifest at {TEST_MANIFEST}")
    return json.loads(TEST_MANIFEST.read_text(encoding="utf-8"))


def run_benchmark(audio_dir: Path, stt_url: str = "http://127.0.0.1:8773/transcribe") -> None:
    items = ensure_manifest()
    refs, hyps, latencies = [], [], []
    for item in items:
        wav = audio_dir / f"{item['id']}.wav"
        if not wav.exists():
            print(f"[SKIP] missing {wav}")
            continue
        t0 = time.perf_counter()
        with wav.open("rb") as f:
            r = httpx.post(stt_url, files={"audio": (wav.name, f, "audio/wav")}, data={"language": item["lang"]}, timeout=30.0)
        r.raise_for_status()
        data = r.json()
        lat = data.get("latency_ms", (time.perf_counter() - t0) * 1000.0)
        refs.append(item["ref"])
        hyps.append(data["text"])
        latencies.append(lat)
        print(f"{item['id']} ({item['lang']}): {lat:.0f}ms | ref={item['ref']} | hyp={data['text']}")

    if refs:
        score = wer(refs, hyps)
        avg_lat = sum(latencies) / len(latencies)
        print(f"\n=== SUMMARY ===\nSamples: {len(refs)}/20 | Overall WER: {score*100:.2f}% | Avg Latency: {avg_lat:.1f}ms")


if __name__ == "__main__":
    ad = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT_DIR / "data" / "stt_samples"
    run_benchmark(ad)
