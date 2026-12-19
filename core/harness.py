"""ORYON High-Level Harness: Harness Memory, Draft Memory, and Candidate Comparison."""

from __future__ import annotations

import time
import uuid
from typing import Any, Callable, Awaitable

from core.memory import OryonMemory, nfc


class OryonHarness:
    """High-level orchestration harness with Harness Memory and Draft Memory analysis."""

    def __init__(self, memory: OryonMemory) -> None:
        self.memory = memory

    def record_system_baseline(self, hardware_report: dict[str, Any]) -> None:
        import json

        self.memory.put_harness_memory(
            namespace="system",
            mem_key="hardware_baseline",
            content=json.dumps(hardware_report, ensure_ascii=False),
            metadata={"captured_at": time.time()},
        )

    def build_context_snapshot(self, limit_turns: int = 6) -> dict[str, Any]:
        """Assemble safe memory context for the LLM prompt."""
        return {
            "preferences": {
                "theme": self.memory.get_pref("theme", "FORGE"),
                "language": self.memory.get_pref("language", "auto"),
                "address_as_sir": self.memory.get_pref("address_as_sir", False),
            },
            "aliases": self.memory.list_aliases(),
            "harness_notes": self.memory.get_harness_memory("user")[:8],
            "recent_turns": self.memory.recent_turns(limit=limit_turns),
            "pending_reminders": self.memory.list_reminders(status="pending"),
        }

    async def compare_candidates(
        self,
        prompt: str,
        candidates: list[tuple[str, Callable[[], Awaitable[str]]]],
        scorer: Callable[[str, float], float] | None = None,
    ) -> dict[str, Any]:
        """Run candidate model/strategy drafts, store in Draft Memory, and pick the best."""
        task_id = f"cmp_{uuid.uuid4().hex[:10]}"
        results: list[dict[str, Any]] = []

        for model_name, fn in candidates:
            t0 = time.perf_counter()
            try:
                text = nfc(await fn())
                err = ""
            except Exception as exc:
                text = ""
                err = str(exc)
            latency_ms = (time.perf_counter() - t0) * 1000.0
            score = 0.0 if err else (scorer(text, latency_ms) if scorer else self._default_score(text, latency_ms))
            results.append(
                {
                    "model_name": model_name,
                    "draft_text": text,
                    "latency_ms": round(latency_ms, 1),
                    "score": round(score, 4),
                    "error": err,
                }
            )

        winner = max(results, key=lambda r: r["score"]) if results else None
        for item in results:
            is_winner = winner is not None and item is winner and not item["error"]
            self.memory.add_draft(
                task_id=task_id,
                prompt=prompt,
                model_name=item["model_name"],
                draft_text=item["draft_text"] or item["error"],
                score=item["score"],
                latency_ms=item["latency_ms"],
                selected=is_winner,
                notes="error" if item["error"] else ("winner" if is_winner else "candidate"),
            )

        return {"task_id": task_id, "winner": winner, "candidates": results}

    @staticmethod
    def _default_score(text: str, latency_ms: float) -> float:
        if not text.strip():
            return 0.0
        length_bonus = min(len(text.strip()) / 120.0, 1.0) * 0.4
        speed_bonus = max(0.0, 1.0 - (latency_ms / 8000.0)) * 0.6
        return length_bonus + speed_bonus
