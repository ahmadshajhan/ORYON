"""Live 4-agent JEPA + Ollama Gemma 4 + Sarvam AI Multi-Voice Showcase for ORYON."""

from __future__ import annotations

import asyncio
import time
from pathlib import Path

from core.agent_hub import generate_and_speak_agent
from core.jepa_world import get_jepa_world

OUT_DIR = Path(r"C:\Assistant\data\demo_voices")
OUT_DIR.mkdir(parents=True, exist_ok=True)


async def main() -> None:
    jw = get_jepa_world()
    # Warm JEPA online learning across 10 civilization ticks
    losses = []
    for i in range(10):
        st = jw.step_all(active_world="Earth_Home" if i < 5 else "Earth_CobaltCity", weather="clear", persist=False)
        losses.append(st["avg_jepa_loss"])
    print(f"[JEPA] 10 civilization ticks | loss: {losses[0]:.4f} -> {losses[-1]:.4f} | agents={len(jw.agents)}")

    prompts = [
        ("raccoon", "What is our mission across the 9 connected worlds?", "Earth_Home", "en-IN"),
        ("robot", "Report world simulation status and JEPA prediction error.", "Earth_Home", "en-IN"),
        ("george", "Is Herbie Beetle tuned and ready for the highway gate?", "Earth_BridgeBay", "en-IN"),
        ("leela", "പുതിയതായി വരുന്നവർക്ക് ഈ ലോകത്തെക്കുറിച്ച് ഒന്ന് പറയാമോ?", "Earth_Home", "ml-IN"),
    ]
    for aid, q, world, lang in prompts:
        t0 = time.perf_counter()
        res = await generate_and_speak_agent(aid, q, world=world, weather="clear", language=lang, synthesize=True)
        dt = time.perf_counter() - t0
        print(f"  [{aid:7s}] {dt:.2f}s | brain={res['brain_model']} | tts={res['tts_engine']}/{res['tts_speaker']} | {res['audio_url']}")
        print(f"            \"{res['text']}\"")


if __name__ == "__main__":
    asyncio.run(main())
