"""Deterministic character memory, planning, reflection, and anti-repetition harness.

Run from repo root:
    python tools/agent/run_character_scenarios.py
"""

from __future__ import annotations

import asyncio
import pathlib
import sys
import tempfile
from collections import Counter

import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
sys.dont_write_bytecode = True


def _run_one_recall(sc: dict, fake_llm: bool = True) -> tuple[bool, str]:
    from core import agent_hub
    from core.agent_memory import AgentMemoryStore

    tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="oryon_mem_"))
    store = AgentMemoryStore(base_dir=tmp_dir)
    aid = sc["agent_id"]

    # Record setup turns (simulating prior session)
    for item in sc.get("setup", []):
        if isinstance(item, dict) and "player_says" in item:
            store.remember(aid, f"Ahmad said: {item['player_says']}", kind="dialogue", source="player")
    # Simulate restart by instantiating a fresh store reading from disk
    if sc.get("restart", False):
        store = AgentMemoryStore(base_dir=tmp_dir)

    query = sc["then"]["player_says"]
    retrieved = store.retrieve(aid, query, k=5)
    prompt_mem = store.format_for_prompt(retrieved)

    if fake_llm:
        reply = agent_hub.deterministic_memory_reply(aid, query, retrieved, world="Earth_Puranadu")
    else:
        reply = prompt_mem

    expected = sc.get("expect", {}).get("contains_any", [])
    low = reply.lower()
    ok = any(tok.lower() in low for tok in expected)
    return ok, f"reply={reply!r} (expected any of {expected}, retrieved={len(retrieved)})"


def _run_one_plan(sc: dict) -> tuple[bool, str]:
    from core.agent_memory import GoalPlanner

    planner = GoalPlanner(sc["agent_id"])
    plan = planner.create_plan(sc["goal"])
    blocked = sc.get("block", "")
    max_steps = int(sc.get("expect", {}).get("max_steps", 40))
    steps = 0
    while not plan.completed and steps < max_steps:
        steps += 1
        cur = plan.current_step
        if cur and blocked and blocked in cur.label and not cur.attempted:
            cur.attempted = True
            planner.replan_on_failure(plan, f"Blocked by {blocked}")
            continue
        planner.advance(plan)

    ok = plan.completed and (not sc["expect"].get("replanned") or plan.replans > 0)
    return ok, f"completed={plan.completed} steps={steps} replans={plan.replans} lessons={plan.lessons}"


def main() -> int:
    chars_dir = REPO_ROOT / "characters"
    scenario_files = sorted(chars_dir.glob("*/scenarios.yaml"))
    if not scenario_files:
        print("FAIL: No character scenario files found.")
        return 1

    passed = 0
    total = 0
    for sf in scenario_files:
        data = yaml.safe_load(sf.read_text(encoding="utf-8")) or []
        for sc in data:
            total += 1
            if sc.get("kind") == "plan":
                ok, info = _run_one_plan(sc)
            else:
                ok, info = _run_one_recall(sc, fake_llm=True)
            passed += int(ok)
            print(f"{'PASS' if ok else 'FAIL'}  {sf.parent.name}/{sc['id']}: {info}")

    # Anti-repetition check: robot over 200 steps with player nearby must NOT spam greet_player >= 150 times
    from core.jepa_world import JepaWorldModel

    tmp_j = pathlib.Path(tempfile.mkdtemp(prefix="oryon_rep_")) / "state.json"
    jm = JepaWorldModel(state_path=tmp_j, seed=42)
    counts = Counter()
    for _ in range(200):
        out = jm.step_agent("robot", weather="clear", player_near=True)
        counts[out["action"]] += 1
    top_act, top_n = counts.most_common(1)[0]
    rep_ok = top_n < 140 and len(counts) >= 3
    total += 1
    passed += int(rep_ok)
    print(f"{'PASS' if rep_ok else 'FAIL'}  anti_repetition/robot_200_steps: top={top_act} ({top_n}/200), distinct={len(counts)}, dist={dict(counts)}")

    print(f"\nSUMMARY: {passed}/{total} character scenarios passed.")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
