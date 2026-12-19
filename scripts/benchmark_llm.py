"""Phase P0/P1 Benchmark: measures real VRAM, RAM, GPU offload (`ollama ps`), cold load, warm TTFT, tokens/sec, and tool calling."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx
import psutil

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.config import load_config  # noqa: E402
from core.memory import OryonMemory  # noqa: E402
from core.state import OryonStateMachine  # noqa: E402
from llm.client import OryonLLMClient  # noqa: E402
from tools.builtin_tools import register_all_tools  # noqa: E402
from tools.registry import ToolRegistry  # noqa: E402


def _ollama_exe() -> str:
    return shutil.which("ollama") or str(
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
    )


def _gpu_vram_mb() -> float:
    res = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
        capture_output=True,
        text=True,
        timeout=5,
    )
    return float(res.stdout.strip().splitlines()[0]) if res.returncode == 0 else 0.0


def _one_turn(url: str, model: str, num_ctx: int, prompt: str) -> dict[str, Any]:
    t0 = time.perf_counter()
    first_tok_ms = 0.0
    eval_count = 0
    eval_duration_ns = 0
    load_duration_ns = 0
    text = ""

    with httpx.Client(timeout=180.0) as client:
        with client.stream(
            "POST",
            f"{url}/api/chat",
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": True,
                "think": False,
                "keep_alive": "10m",
                "options": {"num_ctx": num_ctx},
            },
        ) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if not line.strip():
                    continue
                chunk = json.loads(line)
                tok = (chunk.get("message") or {}).get("content") or ""
                if tok and first_tok_ms == 0.0:
                    first_tok_ms = (time.perf_counter() - t0) * 1000.0
                text += tok
                if chunk.get("done"):
                    eval_count = int(chunk.get("eval_count", 0))
                    eval_duration_ns = int(chunk.get("eval_duration", 1))
                    load_duration_ns = int(chunk.get("load_duration", 0))
                    break

    return {
        "ttft_ms": round(first_tok_ms, 1),
        "load_ms": round(load_duration_ns / 1e6, 1),
        "tokens_per_sec": round(eval_count / max(eval_duration_ns / 1e9, 1e-6), 2),
        "eval_tokens": eval_count,
        "reply": text.strip()[:140],
    }


def benchmark_model(model: str, num_ctx: int = 4096) -> dict[str, Any]:
    url = load_config().get("network", {}).get("ollama_url", "http://127.0.0.1:11434").rstrip("/")
    cold = _one_turn(url, model, num_ctx, "Reply with two words: Systems online.")
    warm = _one_turn(
        url,
        model,
        num_ctx,
        "Explain in two short sentences why GPUs accelerate matrix multiplication.",
    )
    ps = subprocess.run([_ollama_exe(), "ps"], capture_output=True, text=True, timeout=5)
    vram_mb = _gpu_vram_mb()
    ram_used_gb = round(psutil.virtual_memory().used / (1024**3), 2)
    return {
        "model": model,
        "num_ctx": num_ctx,
        "vram_used_mb": vram_mb,
        "ram_used_gb": ram_used_gb,
        "cold_load_ms": cold["load_ms"],
        "cold_ttft_ms": cold["ttft_ms"],
        "warm_ttft_ms": warm["ttft_ms"],
        "warm_tokens_per_sec": warm["tokens_per_sec"],
        "ollama_ps": (ps.stdout or "").strip(),
        "sample_reply": warm["reply"],
    }


async def verify_tool_calling_and_bilingual(model: str) -> None:
    mem = OryonMemory(ROOT_DIR / "data" / "bench_tmp.db")
    sm = OryonStateMachine()
    reg = ToolRegistry(mem, sm)
    register_all_tools(reg, mem, sm)
    client = OryonLLMClient(mem, sm, reg)

    for label, prompt in [
        ("English Q&A", "What is your name and role? Reply in one short spoken sentence."),
        ("Malayalam Q&A", "നിന്റെ പേര് എന്താണ്? മലയാളത്തിൽ ഒരു ചെറിയ വാക്യത്തിൽ പറയൂ."),
        ("Tool Round-Trip (Math)", "Solve x^2 - 5x + 6 = 0 using your math tool and state the roots."),
    ]:
        print(f"\n--- {label} ({model}) ---")
        reply = ""
        tools_called = []
        async for ev in client.stream_turn(prompt, model_override=model):
            if ev["event"] == "token":
                reply += ev["text"]
            elif ev["event"] == "tool_call":
                tools_called.append(f"{ev['name']}({ev['args']})")
        print(f"Tools called: {tools_called}")
        print(f"Reply: {reply.strip()}")


if __name__ == "__main__":
    import asyncio

    models_to_test = sys.argv[1:] or ["gemma4:e4b"]
    rows = []
    for m in models_to_test:
        print(f"Benchmarking {m}...")
        row = benchmark_model(m)
        rows.append(row)
        print(json.dumps(row, indent=2, ensure_ascii=False))

    if rows:
        asyncio.run(verify_tool_calling_and_bilingual(rows[0]["model"]))
