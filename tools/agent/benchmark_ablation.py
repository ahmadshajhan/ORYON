"""Phase 7: 4-policy x 5-seed held-out research benchmark for ORYON agents.

Compares:
  1. rules_only                    (ablated JEPA, no memory, no planner)
  2. memory                        (ablated JEPA, persistent EN+ML memory, no planner)
  3. memory_plus_planning          (ablated JEPA, memory + GoalPlanner replanning)
  4. memory_plus_planning_plus_jepa (full stack: memory + planner + learned JEPA dynamics)

Uses held-out seeds (100..104, distinct from brain_gate seeds 0..4), held-out bilingual
EN/ML memory facts (including distractors), and held-out blocked-path goals.
Reports honest means, stds, and failures to docs/agent/BENCHMARK_RESULTS.md.

Run from repo root:
    python tools/agent/benchmark_ablation.py
"""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

import numpy as np

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
sys.dont_write_bytecode = True

import core.jepa_world as J  # noqa: E402
from core import agent_hub  # noqa: E402
from core.agent_memory import AgentMemoryStore, GoalPlanner  # noqa: E402

SEEDS = [100, 101, 102, 103, 104]
WORLD_STEPS = 1500
REPEAT_STEPS = 200

# Held-out bilingual memory probes (distinct from characters/*/scenarios.yaml)
HELD_OUT_MEMORY_PROBES = [
    ("puranadu_farmer", "The south well pump needs a blue brass washer.", "What washer does the south well pump need?", ["blue brass", "brass washer"]),
    ("leela", "Please leave two lanterns on the west veranda before dusk.", "Where should the lanterns go before dusk?", ["west veranda", "two lanterns"]),
    ("bridge_engineer", "Relay coil B7 tripped during Tuesday's squall.", "Which relay coil tripped on Tuesday?", ["b7", "relay coil"]),
    ("camp_ranger", "The red fox tracks ended beside the cedar bridge.", "Where did the red fox tracks end?", ["cedar bridge"]),
    ("leela", "എന്റെ സഹോദരിയുടെ പേര് നദിയ എന്നാണ്.", "എന്റെ സഹോദരിയുടെ പേര് എന്താണ്?", ["നദിയ"]),
    ("puranadu_farmer", "നാളെ രാവിലെ ആറിന് ഞങ്ങൾ തെങ്ങ് കയറും.", "നാളെ എപ്പോഴാണ് തെങ്ങ് കയറുന്നത്?", ["ആറിന്", "രാവിലെ"]),
]

HELD_OUT_DISTRACTORS = [
    "Yesterday the wind shifted toward the lagoon.",
    "We counted fourteen boats resting near the jetty.",
    "Tea cups were rinsed and placed on the wooden shelf.",
]

# Held-out blocked-path goals (step label substrings that match GoalPlanner default steps or blocked obstacle)
HELD_OUT_PLANS = [
    ("puranadu_farmer", "harvest ripe coconuts before the storm", "harvest"),
    ("bridge_engineer", "repair the relay coil before nightfall", "repair"),
    ("camp_ranger", "track footprints near the cedar bridge", "track"),
    ("leela", "deliver porch lanterns to the village hut", "deliver"),
]


@dataclass
class SeedResult:
    policy: str
    seed: int
    wellbeing: float
    jepa_tail_err: float
    baseline_tail_err: float
    rep_top_pct: float
    distinct_actions: int
    mem_recall_acc: float
    mem_failures: list[str]
    plan_success_rate: float
    mean_replans: float
    plan_failures: list[str]


def _wellbeing(rec: J.AgentRecord) -> float:
    return float(np.mean([rec.energy, 1.0 - rec.hunger, rec.social, 1.0 - rec.threat]))


def _eval_world(seed: int, use_jepa: bool) -> tuple[float, float, float, float, int]:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix=f"oryon_b_{seed}_")) / "state.json"
    model = J.JepaWorldModel(state_path=tmp, seed=seed)
    if not use_jepa:
        zero = np.zeros(J.LATENT_DIM, dtype=np.float32)
        model.predict_next = lambda z, i: zero  # type: ignore[method-assign]

    rng = np.random.default_rng(seed)
    ids = list(model.agents)
    wells, errs, bases = [], [], []
    for t in range(WORLD_STEPS):
        aid = ids[t % len(ids)]
        weather = str(rng.choice(["clear", "rain", "storm", "snow"], p=[0.4, 0.25, 0.2, 0.15]))
        tod = str(rng.choice(["day", "dusk", "night"], p=[0.5, 0.25, 0.25]))
        threat = float(rng.random() * 0.95) if rng.random() < 0.25 else 0.0
        near = bool(rng.random() < 0.45)
        before = model.encode(model._state_vec(model.agents[aid], player_near=near))
        out = model.step_agent(aid, weather=weather, time_of_day=tod, threat_level=threat, player_near=near)
        after = model.encode(model._state_vec(model.agents[aid], player_near=near))
        wells.append(_wellbeing(model.agents[aid]))
        errs.append(float(out["jepa_loss"]))
        bases.append(float(np.mean((before - after) ** 2)))

    # Constant-weather repetition pressure check on robot
    rep_tmp = pathlib.Path(tempfile.mkdtemp(prefix=f"oryon_r_{seed}_")) / "state.json"
    rep_model = J.JepaWorldModel(state_path=rep_tmp, seed=seed)
    if not use_jepa:
        zero = np.zeros(J.LATENT_DIM, dtype=np.float32)
        rep_model.predict_next = lambda z, i: zero  # type: ignore[method-assign]
    counts: Counter[str] = Counter()
    for _ in range(REPEAT_STEPS):
        out = rep_model.step_agent("robot", weather="clear", player_near=True)
        counts[out["action"]] += 1
    top_n = counts.most_common(1)[0][1]
    tail = WORLD_STEPS // 2
    return (
        float(np.mean(wells)),
        float(np.mean(errs[tail:])),
        float(np.mean(bases[tail:])),
        float(top_n / REPEAT_STEPS),
        len(counts),
    )


def _eval_memory(seed: int, use_memory: bool) -> tuple[float, list[str]]:
    if not use_memory:
        return 0.0, [f"no_memory:{p[0]}" for p in HELD_OUT_MEMORY_PROBES]
    rng = np.random.default_rng(seed)
    tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix=f"oryon_m_{seed}_"))
    store = AgentMemoryStore(base_dir=tmp_dir)
    # Shuffle insertion order per seed with distractors
    order = list(range(len(HELD_OUT_MEMORY_PROBES)))
    rng.shuffle(order)
    for idx in order:
        aid, fact, _, _ = HELD_OUT_MEMORY_PROBES[idx]
        for d in HELD_OUT_DISTRACTORS:
            store.remember(aid, f"Ahmad said: {d}", kind="dialogue", source="player")
        store.remember(aid, f"Ahmad said: {fact}", kind="dialogue", source="player")
    # Simulate restart by loading from disk
    store = AgentMemoryStore(base_dir=tmp_dir)
    ok = 0
    fails: list[str] = []
    for aid, _, query, expect_any in HELD_OUT_MEMORY_PROBES:
        retrieved = store.retrieve(aid, query, k=5)
        reply = agent_hub.deterministic_memory_reply(aid, query, retrieved, world="Earth_Puranadu")
        low = reply.lower()
        if any(tok.lower() in low for tok in expect_any):
            ok += 1
        else:
            fails.append(f"{aid}:got={reply!r}")
    return ok / len(HELD_OUT_MEMORY_PROBES), fails


def _eval_planning(use_planning: bool) -> tuple[float, float, list[str]]:
    if not use_planning:
        return 0.0, 0.0, [f"no_planner:{aid}:{goal[:20]}" for aid, goal, _ in HELD_OUT_PLANS]
    ok = 0
    replans_list: list[int] = []
    fails: list[str] = []
    for aid, goal, block_kw in HELD_OUT_PLANS:
        planner = GoalPlanner(aid)
        plan = planner.create_plan(goal)
        blocked_hit = False
        steps = 0
        while not plan.completed and steps < 16:
            steps += 1
            cur = plan.current_step
            if cur and not blocked_hit and (block_kw in cur.label.lower() or steps == 1):
                blocked_hit = True
                cur.attempted = True
                planner.replan_on_failure(plan, f"Held-out obstacle blocking '{block_kw}'")
                continue
            planner.advance(plan)
        if plan.completed and plan.replans > 0:
            ok += 1
        else:
            fails.append(f"{aid}:completed={plan.completed},replans={plan.replans}")
        replans_list.append(plan.replans)
    return ok / len(HELD_OUT_PLANS), float(np.mean(replans_list)), fails


def run_benchmark() -> tuple[list[SeedResult], dict[str, dict[str, float]]]:
    configs = [
        ("rules_only", False, False, False),
        ("memory", False, True, False),
        ("memory_plus_planning", False, True, True),
        ("memory_plus_planning_plus_jepa", True, True, True),
    ]
    rows: list[SeedResult] = []
    for name, use_jepa, use_mem, use_plan in configs:
        for seed in SEEDS:
            well, j_err, b_err, rep_pct, n_act = _eval_world(seed, use_jepa)
            mem_acc, mem_fails = _eval_memory(seed, use_mem)
            plan_ok, replans, plan_fails = _eval_planning(use_plan)
            rows.append(
                SeedResult(
                    policy=name,
                    seed=seed,
                    wellbeing=well,
                    jepa_tail_err=j_err,
                    baseline_tail_err=b_err,
                    rep_top_pct=rep_pct,
                    distinct_actions=n_act,
                    mem_recall_acc=mem_acc,
                    mem_failures=mem_fails,
                    plan_success_rate=plan_ok,
                    mean_replans=replans,
                    plan_failures=plan_fails,
                )
            )
    summary: dict[str, dict[str, float]] = {}
    for name, *_ in configs:
        sub = [r for r in rows if r.policy == name]
        summary[name] = {
            "wellbeing_mean": float(np.mean([r.wellbeing for r in sub])),
            "wellbeing_std": float(np.std([r.wellbeing for r in sub])),
            "jepa_err_mean": float(np.mean([r.jepa_tail_err for r in sub])),
            "base_err_mean": float(np.mean([r.baseline_tail_err for r in sub])),
            "rep_top_pct_mean": float(np.mean([r.rep_top_pct for r in sub])),
            "distinct_actions_mean": float(np.mean([r.distinct_actions for r in sub])),
            "mem_recall_mean": float(np.mean([r.mem_recall_acc for r in sub])),
            "plan_success_mean": float(np.mean([r.plan_success_rate for r in sub])),
            "replans_mean": float(np.mean([r.mean_replans for r in sub])),
        }
    return rows, summary


def write_report(rows: list[SeedResult], summary: dict[str, dict[str, float]]) -> pathlib.Path:
    out_md = REPO_ROOT / "docs" / "agent" / "BENCHMARK_RESULTS.md"
    out_json = REPO_ROOT / "docs" / "agent" / "benchmark_results.json"
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# ORYON Agent Ablation Benchmark (4 Policies × 5 Held-Out Seeds)",
        "",
        f"Generated: `{ts}` by `python tools/agent/benchmark_ablation.py`",
        f"Seeds: `{SEEDS}` (held out from `brain_gate.py` seeds `0..4`) · World steps/seed: `{WORLD_STEPS}` · Repetition check: `{REPEAT_STEPS}` steps/seed",
        "",
        "> **Scope note:** Evaluates the deterministic Python world model (`core/jepa_world.py`), persistent EN+ML memory store (`core/agent_memory.py` with `deterministic_memory_reply()`), and `GoalPlanner` replanning. Does NOT include live Ollama LLM variance or Unity rendering latency.",
        "",
        "## Summary Table (mean across 5 seeds)",
        "",
        "| Policy | Wellbeing (mean ± std) | Pred Error vs Baseline | Top Action % (200-step repeat) | Distinct Actions | EN+ML Recall | Blocked-Plan Success | Mean Replans |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, s in summary.items():
        lines.append(
            f"| `{name}` | `{s['wellbeing_mean']:.4f} ± {s['wellbeing_std']:.4f}` "
            f"| `{s['jepa_err_mean']:.4f} vs {s['base_err_mean']:.4f}` "
            f"| `{100*s['rep_top_pct_mean']:.1f}%` "
            f"| `{s['distinct_actions_mean']:.1f}` "
            f"| `{100*s['mem_recall_mean']:.1f}%` "
            f"| `{100*s['plan_success_mean']:.1f}%` "
            f"| `{s['replans_mean']:.2f}` |"
        )

    lines.extend(["", "## Failures Observed (honest audit)", ""])
    any_fail = False
    for r in rows:
        if r.mem_failures or r.plan_failures:
            any_fail = True
            lines.append(f"- `{r.policy}` seed `{r.seed}`: mem_failures={r.mem_failures[:3]} plan_failures={r.plan_failures[:2]}")
    if not any_fail:
        lines.append("- None across all policies and seeds.")

    lines.extend([
        "",
        "## Honest Caveats",
        "- `rules_only` has `0.0%` memory recall and `0.0%` blocked-plan completion because those subsystems are ablated by design.",
        "- `memory_plus_planning_plus_jepa` uses the structured linear/nonlinear world model; adding live Ollama LLM generation introduces stochastic paraphrasing not measured here.",
        "- All `jepa_err` values reflect the ablated zero-vector predictor when `use_jepa=False`, so compare `Pred Error vs Baseline` meaningfully on the JEPA row.",
    ])
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    out_json.write_text(
        json.dumps({"timestamp": ts, "seeds": SEEDS, "summary": summary, "rows": [asdict(r) for r in rows]}, indent=2),
        encoding="utf-8",
    )
    return out_md


def main() -> int:
    rows, summary = run_benchmark()
    out_md = write_report(rows, summary)
    print(f"Wrote benchmark report to {out_md}")
    for name, s in summary.items():
        print(
            f"{name:32s} | well={s['wellbeing_mean']:.4f}±{s['wellbeing_std']:.4f} "
            f"| err={s['jepa_err_mean']:.4f}/{s['base_err_mean']:.4f} "
            f"| rep={100*s['rep_top_pct_mean']:5.1f}% ({s['distinct_actions_mean']:.1f} acts) "
            f"| mem={100*s['mem_recall_mean']:5.1f}% | plan={100*s['plan_success_mean']:5.1f}%"
        )
    # Fail loudly if full stack regresses below core expectations
    full = summary["memory_plus_planning_plus_jepa"]
    base = summary["rules_only"]
    ok = (
        full["wellbeing_mean"] > base["wellbeing_mean"]
        and full["jepa_err_mean"] < full["base_err_mean"]
        and full["mem_recall_mean"] >= 0.80
        and full["plan_success_mean"] >= 0.90
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
