"""Persistent per-character memory stream, retrieval, reflection, and goal replanning.

Inspired by Generative Agents (arXiv:2304.03442) and Reflexion (arXiv:2303.11366):
- Every character stores memories on disk (`data/agent_memories/<agent_id>.json`)
  with timestamp, kind (observation/dialogue/reflection/plan), importance (1-10),
  source (player/world/self), and optional links to source memory ids.
- Retrieval scores by recency + importance + lexical/Malayalam token relevance.
- GoalPlanner builds explicit step lists and attaches a written lesson when replanning
  around a blocked or failed step.
"""

from __future__ import annotations

import json
import math
import re
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from core.config import ROOT_DIR

DEFAULT_MEMORY_DIR = ROOT_DIR / "data" / "agent_memories"

_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "am", "be", "to", "of", "in", "on", "at",
    "for", "with", "and", "or", "my", "your", "i", "me", "you", "what", "who", "where", "when",
    "did", "do", "does", "that", "this", "it", "ahmad", "said", "please", "can", "tell",
    "എന്റെ", "എന്താണ്", "ആണ്", "എവിടെ",
}

_HIGH_IMPORTANCE_HINTS = (
    "sister", "brother", "mother", "father", "friend", "family", "cat", "dog", "name",
    "promise", "promised", "remember", "favourite", "favorite", "love", "hate", "grew up",
    "helped", "choice", "storm", "harvest", "coconut", "relay", "copper", "wrench", "tarp",
    "tarps", "monsoon", "alert", "firewood", "hut", "barn", "പേര്", "സഹോദരി", "പൂച്ച",
    "കൊച്ചി", "പുറനാട്", "ഓർക്കുക",
)


def _tokenize(text: str) -> set[str]:
    cleaned = re.sub(r"[^\w\u0D00-\u0D7F]+", " ", (text or "").lower())
    out = set()
    for tok in cleaned.split():
        if len(tok) < 2 or tok in _STOPWORDS:
            continue
        out.add(tok)
        # Light plural normalization so "tarp" matches "tarps" and "coconut" matches "coconuts"
        if tok.isascii() and len(tok) > 4 and tok.endswith("s"):
            out.add(tok[:-1])
        # Simple Malayalam case-suffix stem for robust cross-inflection matching
        if not tok.isascii() and len(tok) > 4:
            out.add(tok[:4])
    return out


def estimate_importance(text: str, kind: str = "dialogue") -> int:
    low = (text or "").lower()
    if kind == "reflection":
        return 8
    if kind == "plan":
        return 7
    score = 3
    if any(h in low for h in _HIGH_IMPORTANCE_HINTS):
        score += 5
    if any(ch.isdigit() for ch in low):
        score += 1
    if len(low) > 28:
        score += 1
    return max(1, min(10, score))


@dataclass
class MemoryEntry:
    mem_id: str
    ts: float
    kind: str  # "observation" | "dialogue" | "reflection" | "plan"
    text: str
    importance: int
    source: str  # "player" | "world" | "self"
    tags: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)


class AgentMemoryStore:
    """Disk-backed per-character memory stream with recency/importance/relevance retrieval."""

    def __init__(self, base_dir: Path = DEFAULT_MEMORY_DIR, max_entries: int = 200) -> None:
        self.base_dir = Path(base_dir)
        self.max_entries = max_entries
        self._cache: dict[str, list[MemoryEntry]] = {}

    def _path(self, agent_id: str) -> Path:
        safe = re.sub(r"[^a-zA-Z0-9_\-]", "_", agent_id)
        return self.base_dir / f"{safe}.json"

    def _load(self, agent_id: str) -> list[MemoryEntry]:
        if agent_id in self._cache:
            return self._cache[agent_id]
        fp = self._path(agent_id)
        entries: list[MemoryEntry] = []
        if fp.exists():
            raw = json.loads(fp.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                for item in raw:
                    if isinstance(item, dict) and "text" in item:
                        entries.append(
                            MemoryEntry(
                                mem_id=str(item.get("mem_id", uuid.uuid4().hex[:8])),
                                ts=float(item.get("ts", time.time())),
                                kind=str(item.get("kind", "dialogue")),
                                text=str(item["text"]),
                                importance=int(item.get("importance", 3)),
                                source=str(item.get("source", "player")),
                                tags=list(item.get("tags", [])),
                                links=list(item.get("links", [])),
                            )
                        )
        self._cache[agent_id] = entries
        return entries

    def _save(self, agent_id: str) -> None:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        fp = self._path(agent_id)
        entries = self._cache.get(agent_id, [])[-self.max_entries:]
        fp.write_text(
            json.dumps([asdict(e) for e in entries], indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def remember(
        self,
        agent_id: str,
        text: str,
        kind: str = "dialogue",
        source: str = "player",
        importance: int | None = None,
        tags: list[str] | None = None,
        links: list[str] | None = None,
    ) -> MemoryEntry:
        clean = (text or "").strip()
        if not clean:
            raise ValueError("Memory text cannot be empty")
        entries = self._load(agent_id)
        imp = int(importance) if importance is not None else estimate_importance(clean, kind=kind)
        entry = MemoryEntry(
            mem_id=uuid.uuid4().hex[:10],
            ts=time.time(),
            kind=kind,
            text=clean,
            importance=max(1, min(10, imp)),
            source=source,
            tags=list(tags or []),
            links=list(links or []),
        )
        entries.append(entry)
        if len(entries) > self.max_entries:
            self._cache[agent_id] = entries[-self.max_entries:]
        self._save(agent_id)
        return entry

    def all_memories(self, agent_id: str) -> list[MemoryEntry]:
        return list(self._load(agent_id))

    def retrieve(self, agent_id: str, query: str, k: int = 5, now: float | None = None) -> list[MemoryEntry]:
        entries = self._load(agent_id)
        if not entries:
            return []
        cur_ts = now if now is not None else time.time()
        q_toks = _tokenize(query)
        scored: list[tuple[float, MemoryEntry]] = []
        for e in entries:
            age_hours = max(0.0, (cur_ts - e.ts) / 3600.0)
            recency = math.pow(0.985, min(age_hours, 240.0))
            importance = e.importance / 10.0
            e_toks = _tokenize(e.text)
            if q_toks and e_toks:
                overlap = len(q_toks & e_toks)
                relevance = overlap / max(1, min(len(q_toks), 4))
            else:
                relevance = 0.0
            # Prioritize factual player/world observations over guesses and keep relevance decisive
            src_bonus = 0.15 if e.source in ("player", "world") else 0.0
            total = 0.25 * recency + 0.35 * importance + 1.8 * relevance + src_bonus
            scored.append((total, e))
        scored.sort(key=lambda pair: (pair[0], pair[1].ts), reverse=True)
        return [e for _, e in scored[:k]]

    def reflect(self, agent_id: str, min_new: int = 5) -> MemoryEntry | None:
        entries = self._load(agent_id)
        last_ref_idx = -1
        for i, e in enumerate(entries):
            if e.kind == "reflection":
                last_ref_idx = i
        recent = [e for e in entries[last_ref_idx + 1:] if e.kind != "reflection"]
        if len(recent) < min_new:
            return None
        top = sorted(recent, key=lambda e: e.importance, reverse=True)[:3]
        summary = "Reflection: " + " | ".join(e.text[:90] for e in top)
        return self.remember(
            agent_id,
            summary,
            kind="reflection",
            source="self",
            importance=8,
            links=[e.mem_id for e in top],
        )

    @staticmethod
    def format_for_prompt(entries: list[MemoryEntry]) -> str:
        if not entries:
            return "None yet."
        lines = []
        for e in entries:
            label = "FACT" if e.source in ("player", "world") else e.kind.upper()
            lines.append(f"- [{label} imp={e.importance}] {e.text}")
        return "\n".join(lines)


@dataclass
class PlanStep:
    label: str
    success_check: str
    attempted: bool = False
    done: bool = False


@dataclass
class GoalPlan:
    agent_id: str
    goal: str
    steps: list[PlanStep]
    current_idx: int = 0
    replans: int = 0
    lessons: list[str] = field(default_factory=list)

    @property
    def current_step(self) -> PlanStep | None:
        if 0 <= self.current_idx < len(self.steps):
            return self.steps[self.current_idx]
        return None

    @property
    def completed(self) -> bool:
        return self.current_idx >= len(self.steps)


class GoalPlanner:
    """Explicit goal + multi-step plan manager with Reflexion-style replanning on failure."""

    def __init__(self, agent_id: str) -> None:
        self.agent_id = agent_id

    def create_plan(self, goal: str) -> GoalPlan:
        g = (goal or "").lower()
        if "coconut" in g or "harvest" in g:
            steps = [
                PlanStep("walk_coconut_path_to_palms", "arrived_at_palm_grove"),
                PlanStep("collect_ripe_coconuts", "has_coconuts>=3"),
                PlanStep("carry_coconuts_to_big_barn", "stored_in_barn"),
            ]
        elif "relay" in g or "repair" in g:
            steps = [
                PlanStep("cross_bridge_road_to_relay", "arrived_at_relay"),
                PlanStep("inspect_relay_coil", "fault_identified"),
                PlanStep("install_copper_wire_fix", "relay_online"),
            ]
        else:
            steps = [
                PlanStep(f"travel_to_{g[:24]}", "arrived"),
                PlanStep(f"perform_{g[:24]}", "task_done"),
                PlanStep("verify_world_state", "confirmed"),
            ]
        return GoalPlan(agent_id=self.agent_id, goal=goal, steps=steps)

    def advance(self, plan: GoalPlan) -> None:
        cur = plan.current_step
        if cur is None:
            return
        cur.attempted = True
        cur.done = True
        plan.current_idx += 1

    def replan_on_failure(self, plan: GoalPlan, reason: str) -> GoalPlan:
        cur = plan.current_step
        plan.replans += 1
        lesson = f"Step '{cur.label if cur else 'unknown'}' failed ({reason}); take alternate route."
        plan.lessons.append(lesson)
        if cur is None:
            return plan
        # Choose a concrete alternate path name that avoids the blocked segment
        low = f"{cur.label} {reason}".lower()
        if "coconut" in low or "palm" in low:
            alt_label = "take_west_farm_lane_to_palms"
        elif "bridge" in low or "relay" in low:
            alt_label = "take_lake_shore_boat_bypass_to_relay"
        else:
            alt_label = f"alternate_route_{plan.replans}"
        plan.steps[plan.current_idx] = PlanStep(alt_label, cur.success_check)
        return plan
